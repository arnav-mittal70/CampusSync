from datetime import datetime, timezone
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    send_file,
    abort,
)
from flask_login import current_user
from app.extensions import db
from app.models import (
    Event,
    EventRegistration,
    Attendance,
    Contribution,
    Certificate,
    Community,
    CommunityMember,
    Notification,
    StudentProfile,
)
from app.utils.decorators import student_required
from app.utils.uploads import save_uploaded_image
from app.services.points_service import get_achievement_level, get_student_badges, get_leaderboard
from app.services.analytics_service import get_student_participation_chart
from app.services.certificate_service import generate_certificate_pdf
from app.services.qr_service import slugify

student_bp = Blueprint("student", __name__)


@student_bp.route("/dashboard")
@student_required
def dashboard():
    profile = current_user.student_profile
    if not profile:
        profile = StudentProfile(user_id=current_user.id, portfolio_slug=slugify(current_user.full_name))
        db.session.add(profile)
        db.session.commit()

    registrations = EventRegistration.query.filter_by(user_id=current_user.id).all()
    active_regs = [r for r in registrations if r.status in ("approved", "pending")]
    attended_count = Attendance.query.filter_by(user_id=current_user.id, status="present").count()
    cert_count = Certificate.query.filter_by(user_id=current_user.id).count()
    total_points = current_user.total_points
    level_info = get_achievement_level(total_points)
    badges = get_student_badges(current_user)

    upcoming_events = (
        Event.query.filter(Event.status.in_(["upcoming", "ongoing"]))
        .order_by(Event.event_date.asc())
        .limit(4)
        .all()
    )
    registered_event_ids = {r.event_id for r in active_regs}
    recommended_events = [
        e for e in Event.query.filter(Event.status == "upcoming").order_by(Event.event_date.asc()).all()
        if e.id not in registered_event_ids
    ][:3]

    recent_contributions = (
        Contribution.query.filter_by(user_id=current_user.id)
        .order_by(Contribution.awarded_at.desc())
        .limit(5)
        .all()
    )
    chart_data = get_student_participation_chart(current_user.id)

    return render_template(
        "student/dashboard.html",
        profile=profile,
        total_registered=len(active_regs),
        attended_count=attended_count,
        total_points=total_points,
        cert_count=cert_count,
        level_info=level_info,
        badges=badges,
        upcoming_events=upcoming_events,
        recommended_events=recommended_events,
        recent_contributions=recent_contributions,
        chart_data=chart_data,
    )


@student_bp.route("/events/<int:event_id>/register", methods=["POST"])
@student_required
def register_event(event_id):
    event = db.session.get(Event, event_id)
    if not event:
        abort(404)

    existing = EventRegistration.query.filter_by(
        event_id=event.id, user_id=current_user.id
    ).first()

    if existing and existing.status in ("approved", "pending"):
        flash("You are already registered for this event.", "warning")
        return redirect(url_for("public.event_detail", slug=event.slug))

    if not event.is_registration_open or event.status not in ("upcoming", "ongoing"):
        flash("Registrations are closed for this event.", "danger")
        return redirect(url_for("public.event_detail", slug=event.slug))

    if event.is_deadline_passed:
        flash("The registration deadline for this event has passed.", "danger")
        return redirect(url_for("public.event_detail", slug=event.slug))

    if event.is_full:
        flash("This event has reached its maximum participant capacity.", "danger")
        return redirect(url_for("public.event_detail", slug=event.slug))

    new_status = "pending" if event.requires_approval else "approved"
    notes = request.form.get("notes", "").strip()[:300]

    if existing:
        existing.status = new_status
        existing.notes = notes
    else:
        reg = EventRegistration(
            event_id=event.id,
            user_id=current_user.id,
            status=new_status,
            notes=notes,
        )
        db.session.add(reg)

    db.session.add(
        Notification(
            user_id=current_user.id,
            title="Event Registration Confirmed" if new_status == "approved" else "Registration Submitted",
            message=f"Your registration for '{event.title}' is {new_status}.",
            category="event",
            link=url_for("student.registrations"),
        )
    )
    db.session.commit()

    msg = (
        "Successfully registered for the event!"
        if new_status == "approved"
        else "Registration submitted and awaiting organizer approval."
    )
    flash(msg, "success")
    return redirect(url_for("public.event_detail", slug=event.slug))


@student_bp.route("/registrations/<int:reg_id>/cancel", methods=["POST"])
@student_required
def cancel_registration(reg_id):
    reg = db.session.get(EventRegistration, reg_id)
    if not reg or reg.user_id != current_user.id:
        abort(403)

    attendance = Attendance.query.filter_by(
        event_id=reg.event_id, user_id=current_user.id, status="present"
    ).first()
    if attendance:
        flash("Cannot cancel registration after attendance has been verified.", "warning")
        return redirect(url_for("student.registrations"))

    if reg.event.status == "completed":
        flash("Cannot cancel registration for a completed event.", "warning")
        return redirect(url_for("student.registrations"))

    reg.status = "cancelled"
    db.session.commit()
    flash("Your registration has been cancelled.", "info")
    return redirect(request.referrer or url_for("student.registrations"))


@student_bp.route("/registrations")
@student_required
def registrations():
    regs = (
        EventRegistration.query.filter_by(user_id=current_user.id)
        .order_by(EventRegistration.registered_at.desc())
        .all()
    )
    return render_template("student/registrations.html", registrations=regs)


@student_bp.route("/attendance")
@student_required
def attendance():
    records = (
        Attendance.query.filter_by(user_id=current_user.id)
        .order_by(Attendance.verified_at.desc())
        .all()
    )
    return render_template("student/attendance.html", records=records)


def _validate_qr_checkin(token_val: str):
    """Validate QR token, organizer active toggle, student registration, and duplicate attendance."""
    if not token_val:
        return None, "Please provide a valid QR token or check-in code.", "danger", url_for("student.attendance")

    event = Event.query.filter_by(qr_token=token_val).first()
    if not event:
        return None, "Invalid QR code. No matching event found.", "danger", url_for("student.attendance")

    if not event.qr_active:
        return None, "QR check-in is currently closed by the organizer for this event.", "warning", url_for("student.attendance")

    reg = EventRegistration.query.filter_by(
        event_id=event.id, user_id=current_user.id, status="approved"
    ).first()
    if not reg:
        return None, "You must have an approved registration for this event before checking in.", "danger", url_for("public.event_detail", slug=event.slug)

    existing_att = Attendance.query.filter_by(
        event_id=event.id, user_id=current_user.id
    ).first()
    if existing_att:
        return None, "Your attendance for this event is already verified.", "info", url_for("student.attendance")

    return event, None, None, None


@student_bp.route("/qr-checkin", methods=["GET", "POST"])
@student_bp.route("/qr-checkin/<token>", methods=["GET", "POST"])
@student_required
def qr_checkin(token=None):
    token_val = (token or request.form.get("token") or "").strip()
    if token_val and ("/qr-checkin/" in token_val):
        token_val = token_val.split("?")[0].rstrip("/").split("/")[-1]

    if request.method == "GET":
        if token is None:
            return render_template("student/scan_qr.html")

        event, err_msg, err_cat, redir = _validate_qr_checkin(token_val)
        if err_msg:
            flash(err_msg, err_cat)
            return redirect(redir)
        return render_template("student/confirm_qr.html", event=event)

    # POST: CSRF-protected attendance recording
    event, err_msg, err_cat, redir = _validate_qr_checkin(token_val)
    if err_msg:
        flash(err_msg, err_cat)
        return redirect(redir)

    att = Attendance(
        event_id=event.id,
        user_id=current_user.id,
        marked_by_id=event.organization.user_id,
        method="qr_code",
        status="present",
        verified_at=datetime.now(timezone.utc),
    )
    db.session.add(att)

    # Award base participation points if not already awarded for this event
    existing_pts = Contribution.query.filter_by(
        user_id=current_user.id, event_id=event.id, contribution_type="participation"
    ).first()
    awarded_pts = 0
    if not existing_pts and event.points_value > 0:
        awarded_pts = event.points_value
        db.session.add(
            Contribution(
                user_id=current_user.id,
                organization_id=event.organization_id,
                event_id=event.id,
                recorded_by_id=event.organization.user_id,
                contribution_type="participation",
                title=f"Verified QR Check-in: {event.title}",
                description="Earned via verified QR attendance.",
                points=event.points_value,
            )
        )

    db.session.add(
        Notification(
            user_id=current_user.id,
            title="Attendance Verified!",
            message=f"QR check-in confirmed for '{event.title}' (+{awarded_pts} pts).",
            category="success",
            link=url_for("student.attendance"),
        )
    )
    db.session.commit()
    flash(f"Attendance verified for {event.title}! +{awarded_pts} points awarded.", "success")
    return redirect(url_for("student.attendance"))


@student_bp.route("/certificates")
@student_required
def certificates():
    certs = (
        Certificate.query.filter_by(user_id=current_user.id)
        .order_by(Certificate.issue_date.desc())
        .all()
    )
    return render_template("student/certificates.html", certificates=certs)


@student_bp.route("/certificates/<int:cert_id>/download")
@student_required
def download_certificate(cert_id):
    cert = db.session.get(Certificate, cert_id)
    if not cert or cert.user_id != current_user.id:
        abort(403)
    pdf_buffer = generate_certificate_pdf(cert)
    filename = f"CampusSync_Certificate_{cert.certificate_code}.pdf"
    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf",
    )


@student_bp.route("/communities")
@student_required
def communities():
    all_communities = Community.query.filter_by(is_active=True).order_by(Community.name.asc()).all()
    my_ids = {m.community_id for m in current_user.community_memberships}
    return render_template(
        "student/communities.html", communities=all_communities, my_community_ids=my_ids
    )


@student_bp.route("/communities/<int:community_id>/join", methods=["POST"])
@student_required
def join_community(community_id):
    community = db.session.get(Community, community_id)
    if not community or not community.is_active:
        abort(404)
    existing = CommunityMember.query.filter_by(
        community_id=community.id, user_id=current_user.id
    ).first()
    if existing:
        flash("You are already a member of this community.", "info")
    else:
        db.session.add(CommunityMember(community_id=community.id, user_id=current_user.id))
        db.session.commit()
        flash(f"Joined {community.name}!", "success")
    return redirect(request.referrer or url_for("student.communities"))


@student_bp.route("/communities/<int:community_id>/leave", methods=["POST"])
@student_required
def leave_community(community_id):
    membership = CommunityMember.query.filter_by(
        community_id=community_id, user_id=current_user.id
    ).first()
    if membership:
        db.session.delete(membership)
        db.session.commit()
        flash("You have left the community.", "info")
    return redirect(request.referrer or url_for("student.communities"))


@student_bp.route("/achievements")
@student_required
def achievements():
    contributions = (
        Contribution.query.filter_by(user_id=current_user.id)
        .order_by(Contribution.awarded_at.desc())
        .all()
    )
    total_points = current_user.total_points
    level_info = get_achievement_level(total_points)
    badges = get_student_badges(current_user)
    leaderboard = get_leaderboard(limit=10)
    return render_template(
        "student/achievements.html",
        contributions=contributions,
        total_points=total_points,
        level_info=level_info,
        badges=badges,
        leaderboard=leaderboard,
    )


@student_bp.route("/profile", methods=["GET", "POST"])
@student_required
def profile():
    prof = current_user.student_profile
    if not prof:
        prof = StudentProfile(user_id=current_user.id, portfolio_slug=slugify(current_user.full_name))
        db.session.add(prof)
        db.session.commit()

    if request.method == "POST":
        new_sid = request.form.get("student_id_number", "").strip() or None
        if new_sid:
            dup_sid = StudentProfile.query.filter(
                StudentProfile.student_id_number == new_sid,
                StudentProfile.id != prof.id,
            ).first()
            if dup_sid:
                flash("That Student ID number is already assigned to another student.", "danger")
                return render_template("student/profile.html", profile=prof)

        current_user.full_name = request.form.get("full_name", current_user.full_name).strip()
        prof.student_id_number = new_sid
        prof.college_name = request.form.get("college_name", "").strip() or "CampusSync University"
        prof.department = request.form.get("department", "").strip()
        prof.year_of_study = request.form.get("year_of_study", "").strip()
        grad_year = request.form.get("graduation_year", "").strip()
        prof.graduation_year = int(grad_year) if grad_year.isdigit() else None
        prof.phone = request.form.get("phone", "").strip()
        prof.bio = request.form.get("bio", "").strip()
        prof.skills = request.form.get("skills", "").strip()
        prof.interests = request.form.get("interests", "").strip()
        prof.linkedin_url = request.form.get("linkedin_url", "").strip()
        prof.github_url = request.form.get("github_url", "").strip()

        avatar_file = request.files.get("avatar")
        if avatar_file and avatar_file.filename:
            try:
                current_user.avatar_url = save_uploaded_image(
                    avatar_file, subfolder="avatars", max_size=(512, 512)
                )
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("student/profile.html", profile=prof)

        db.session.commit()
        flash("Profile updated successfully!", "success")
        return redirect(url_for("student.profile"))

    return render_template("student/profile.html", profile=prof)


@student_bp.route("/settings", methods=["GET", "POST"])
@student_required
def settings():
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")

        if not current_user.check_password(current_pw):
            flash("Current password is incorrect.", "danger")
        elif len(new_pw) < 6:
            flash("New password must be at least 6 characters.", "danger")
        elif new_pw != confirm_pw:
            flash("New passwords do not match.", "danger")
        else:
            current_user.set_password(new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("student.settings"))

    return render_template("student/settings.html")
