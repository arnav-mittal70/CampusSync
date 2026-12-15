from datetime import datetime, timezone
import uuid
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    abort,
    send_file,
)
from flask_login import current_user
from app.extensions import db
from app.models import (
    Event,
    Category,
    Community,
    Organization,
    EventRegistration,
    Attendance,
    Contribution,
    Certificate,
    Notification,
    User,
)
from app.utils.decorators import organization_required
from app.utils.uploads import save_uploaded_image
from app.services.qr_service import generate_event_qr, slugify
from app.services.points_service import CONTRIBUTION_TYPES
from app.services.analytics_service import get_organization_performance_chart
from app.services.certificate_service import generate_certificate_pdf

org_bp = Blueprint("organization", __name__)


def _get_org():
    if not current_user.organization:
        abort(403)
    return current_user.organization


def _parse_dt(val: str) -> datetime:
    dt = datetime.fromisoformat(val)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@org_bp.route("/dashboard")
@organization_required
def dashboard():
    org = _get_org()
    events = Event.query.filter_by(organization_id=org.id).order_by(Event.event_date.desc()).all()
    event_ids = [e.id for e in events]

    total_registrations = (
        EventRegistration.query.filter(
            EventRegistration.event_id.in_(event_ids),
            EventRegistration.status.in_(["approved", "pending"]),
        ).count()
        if event_ids
        else 0
    )
    total_attendance = (
        Attendance.query.filter(
            Attendance.event_id.in_(event_ids), Attendance.status == "present"
        ).count()
        if event_ids
        else 0
    )
    total_contributions = Contribution.query.filter_by(organization_id=org.id).count()
    total_certificates = Certificate.query.filter_by(organization_id=org.id).count()

    recent_registrations = (
        EventRegistration.query.filter(EventRegistration.event_id.in_(event_ids))
        .order_by(EventRegistration.registered_at.desc())
        .limit(6)
        .all()
        if event_ids
        else []
    )
    chart_data = get_organization_performance_chart(org.id)

    return render_template(
        "organization/dashboard.html",
        org=org,
        events=events,
        total_events=len(events),
        total_registrations=total_registrations,
        total_attendance=total_attendance,
        total_contributions=total_contributions,
        total_certificates=total_certificates,
        recent_registrations=recent_registrations,
        chart_data=chart_data,
    )


@org_bp.route("/events")
@organization_required
def manage_events():
    org = _get_org()
    events = Event.query.filter_by(organization_id=org.id).order_by(Event.event_date.desc()).all()
    return render_template("organization/manage_events.html", org=org, events=events)


@org_bp.route("/events/create", methods=["GET", "POST"])
@organization_required
def create_event():
    org = _get_org()
    if not org.is_verified:
        flash(
            "Your organization is pending admin verification. You can update your profile, but cannot publish events until verified.",
            "warning",
        )
        return redirect(url_for("organization.dashboard"))

    categories = Category.query.filter_by(is_active=True).all()
    communities = Community.query.filter_by(organization_id=org.id, is_active=True).all()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        venue = request.form.get("venue", "").strip()
        category_id = request.form.get("category_id", type=int)
        community_id = request.form.get("community_id", type=int) or None
        event_date_str = request.form.get("event_date", "").strip()
        end_date_str = request.form.get("end_date", "").strip()
        deadline_str = request.form.get("registration_deadline", "").strip()
        max_participants = request.form.get("max_participants", type=int) or 100
        points_value = request.form.get("points_value", type=int) or 20
        requires_approval = bool(request.form.get("requires_approval"))

        if not title or not description or not venue or not event_date_str or not deadline_str:
            flash("Please fill in all required event fields.", "danger")
            return render_template(
                "organization/create_event.html",
                org=org,
                categories=categories,
                communities=communities,
            )

        try:
            event_date = _parse_dt(event_date_str)
            deadline = _parse_dt(deadline_str)
            end_date = _parse_dt(end_date_str) if end_date_str else None
        except ValueError:
            flash("Invalid date/time format.", "danger")
            return render_template(
                "organization/create_event.html",
                org=org,
                categories=categories,
                communities=communities,
            )

        banner_url = None
        banner_file = request.files.get("banner")
        if banner_file and banner_file.filename:
            try:
                banner_url = save_uploaded_image(banner_file, subfolder="banners")
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template(
                    "organization/create_event.html",
                    org=org,
                    categories=categories,
                    communities=communities,
                )

        ev = Event(
            organization_id=org.id,
            community_id=community_id,
            category_id=category_id,
            title=title,
            slug=slugify(title),
            description=description,
            venue=venue,
            banner_url=banner_url,
            event_date=event_date,
            end_date=end_date,
            registration_deadline=deadline,
            max_participants=max(1, max_participants),
            points_value=max(0, points_value),
            requires_approval=requires_approval,
            is_registration_open=True,
            status="upcoming",
        )
        db.session.add(ev)
        db.session.flush()
        generate_event_qr(ev)
        db.session.commit()

        flash("Event created successfully with a unique QR check-in code!", "success")
        return redirect(url_for("organization.manage_events"))

    return render_template(
        "organization/create_event.html",
        org=org,
        categories=categories,
        communities=communities,
    )


@org_bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@organization_required
def edit_event(event_id):
    org = _get_org()
    event = db.session.get(Event, event_id)
    if not event or event.organization_id != org.id:
        abort(403)

    categories = Category.query.filter_by(is_active=True).all()
    communities = Community.query.filter_by(organization_id=org.id, is_active=True).all()

    if request.method == "POST":
        event.title = request.form.get("title", event.title).strip()
        event.description = request.form.get("description", event.description).strip()
        event.venue = request.form.get("venue", event.venue).strip()
        event.category_id = request.form.get("category_id", type=int)
        event.community_id = request.form.get("community_id", type=int) or None
        event.max_participants = max(1, request.form.get("max_participants", type=int) or event.max_participants)
        event.points_value = max(0, request.form.get("points_value", type=int) or 0)
        event.status = request.form.get("status", event.status)
        event.is_registration_open = bool(request.form.get("is_registration_open"))
        event.requires_approval = bool(request.form.get("requires_approval"))

        event_date_str = request.form.get("event_date", "").strip()
        deadline_str = request.form.get("registration_deadline", "").strip()
        end_date_str = request.form.get("end_date", "").strip()
        try:
            if event_date_str:
                event.event_date = _parse_dt(event_date_str)
            if deadline_str:
                event.registration_deadline = _parse_dt(deadline_str)
            if end_date_str:
                event.end_date = _parse_dt(end_date_str)
        except ValueError:
            flash("Invalid date/time format.", "danger")
            return render_template(
                "organization/edit_event.html",
                org=org,
                event=event,
                categories=categories,
                communities=communities,
            )

        banner_file = request.files.get("banner")
        if banner_file and banner_file.filename:
            try:
                event.banner_url = save_uploaded_image(banner_file, subfolder="banners")
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template(
                    "organization/edit_event.html",
                    org=org,
                    event=event,
                    categories=categories,
                    communities=communities,
                )

        db.session.commit()
        flash("Event updated successfully!", "success")
        return redirect(url_for("organization.manage_events"))

    return render_template(
        "organization/edit_event.html",
        org=org,
        event=event,
        categories=categories,
        communities=communities,
    )


@org_bp.route("/events/<int:event_id>/delete", methods=["POST"])
@organization_required
def delete_event(event_id):
    org = _get_org()
    event = db.session.get(Event, event_id)
    if not event or event.organization_id != org.id:
        abort(403)
    db.session.delete(event)
    db.session.commit()
    flash("Event deleted.", "info")
    return redirect(url_for("organization.manage_events"))


@org_bp.route("/events/<int:event_id>/toggle-registration", methods=["POST"])
@organization_required
def toggle_registration(event_id):
    org = _get_org()
    event = db.session.get(Event, event_id)
    if not event or event.organization_id != org.id:
        abort(403)
    event.is_registration_open = not event.is_registration_open
    db.session.commit()
    state = "opened" if event.is_registration_open else "closed"
    flash(f"Registrations {state} for {event.title}.", "info")
    return redirect(request.referrer or url_for("organization.manage_events"))


@org_bp.route("/registrations")
@organization_required
def registrations():
    org = _get_org()
    event_id = request.args.get("event_id", type=int)
    events = Event.query.filter_by(organization_id=org.id).order_by(Event.event_date.desc()).all()
    event_ids = [e.id for e in events]

    query = EventRegistration.query.filter(EventRegistration.event_id.in_(event_ids)) if event_ids else None
    if query is not None and event_id:
        query = query.filter(EventRegistration.event_id == event_id)

    regs = query.order_by(EventRegistration.registered_at.desc()).all() if query is not None else []
    return render_template(
        "organization/registrations.html",
        org=org,
        events=events,
        registrations=regs,
        selected_event_id=event_id,
    )


@org_bp.route("/registrations/<int:reg_id>/status", methods=["POST"])
@organization_required
def update_registration_status(reg_id):
    org = _get_org()
    reg = db.session.get(EventRegistration, reg_id)
    if not reg or reg.event.organization_id != org.id:
        abort(403)

    new_status = request.form.get("status", "")
    if new_status not in ("approved", "rejected"):
        flash("Invalid registration status.", "danger")
        return redirect(url_for("organization.registrations"))

    reg.status = new_status
    db.session.add(
        Notification(
            user_id=reg.user_id,
            title=f"Registration {new_status.title()}",
            message=f"Your registration for '{reg.event.title}' was {new_status} by {org.name}.",
            category="success" if new_status == "approved" else "warning",
            link=url_for("student.registrations"),
        )
    )
    db.session.commit()
    flash(f"Registration marked as {new_status}.", "success")
    return redirect(request.referrer or url_for("organization.registrations"))


@org_bp.route("/attendance")
@organization_required
def attendance():
    org = _get_org()
    events = Event.query.filter_by(organization_id=org.id).order_by(Event.event_date.desc()).all()
    event_id = request.args.get("event_id", type=int) or (events[0].id if events else None)
    selected_event = None
    approved_regs = []
    attended_user_ids = set()

    if event_id:
        selected_event = db.session.get(Event, event_id)
        if not selected_event or selected_event.organization_id != org.id:
            abort(403)
        if not selected_event.qr_code_path:
            generate_event_qr(selected_event)
            db.session.commit()
        approved_regs = (
            EventRegistration.query.filter_by(event_id=selected_event.id, status="approved")
            .order_by(EventRegistration.registered_at.asc())
            .all()
        )
        attended_user_ids = {
            a.user_id
            for a in Attendance.query.filter_by(event_id=selected_event.id, status="present").all()
        }

    return render_template(
        "organization/attendance.html",
        org=org,
        events=events,
        selected_event=selected_event,
        approved_regs=approved_regs,
        attended_user_ids=attended_user_ids,
    )


@org_bp.route("/attendance/<int:event_id>/toggle-qr", methods=["POST"])
@organization_required
def toggle_qr(event_id):
    org = _get_org()
    event = db.session.get(Event, event_id)
    if not event or event.organization_id != org.id:
        abort(403)
    event.qr_active = not event.qr_active
    db.session.commit()
    state = "activated" if event.qr_active else "paused"
    flash(f"QR attendance check-in {state} for {event.title}.", "success")
    return redirect(url_for("organization.attendance", event_id=event.id))


@org_bp.route("/attendance/<int:event_id>/mark", methods=["POST"])
@organization_required
def mark_attendance(event_id):
    org = _get_org()
    event = db.session.get(Event, event_id)
    if not event or event.organization_id != org.id:
        abort(403)

    user_id = request.form.get("user_id", type=int)
    reg = EventRegistration.query.filter_by(
        event_id=event.id, user_id=user_id, status="approved"
    ).first()
    if not reg:
        flash("Student does not have an approved registration for this event.", "danger")
        return redirect(url_for("organization.attendance", event_id=event.id))

    existing = Attendance.query.filter_by(event_id=event.id, user_id=user_id).first()
    if existing:
        flash("Attendance is already recorded for this student.", "warning")
        return redirect(url_for("organization.attendance", event_id=event.id))

    db.session.add(
        Attendance(
            event_id=event.id,
            user_id=user_id,
            marked_by_id=current_user.id,
            method="manual",
            status="present",
        )
    )
    existing_pts = Contribution.query.filter_by(
        user_id=user_id, event_id=event.id, contribution_type="participation"
    ).first()
    if not existing_pts and event.points_value > 0:
        db.session.add(
            Contribution(
                user_id=user_id,
                organization_id=org.id,
                event_id=event.id,
                recorded_by_id=current_user.id,
                contribution_type="participation",
                title=f"Verified Attendance: {event.title}",
                description="Marked present by organizer.",
                points=event.points_value,
            )
        )
    db.session.commit()
    flash("Attendance marked and participation points awarded.", "success")
    return redirect(url_for("organization.attendance", event_id=event.id))


@org_bp.route("/contributions", methods=["GET", "POST"])
@organization_required
def contributions():
    org = _get_org()
    events = Event.query.filter_by(organization_id=org.id).order_by(Event.event_date.desc()).all()
    students = User.query.filter_by(role="student", is_active=True).order_by(User.full_name.asc()).all()

    if request.method == "POST":
        user_id = request.form.get("user_id", type=int)
        event_id = request.form.get("event_id", type=int) or None
        ctype = request.form.get("contribution_type", "volunteer")
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        points = request.form.get("points", type=int)

        if ctype not in CONTRIBUTION_TYPES:
            ctype = "volunteer"
        if points is None or points < 1:
            points = CONTRIBUTION_TYPES[ctype]["default_points"]

        student = db.session.get(User, user_id) if user_id else None
        if not student or student.role != "student":
            flash("Please select a valid student.", "danger")
            return redirect(url_for("organization.contributions"))
        if not title:
            title = CONTRIBUTION_TYPES[ctype]["label"]

        if event_id:
            ev = db.session.get(Event, event_id)
            if not ev or ev.organization_id != org.id:
                abort(403)

        db.session.add(
            Contribution(
                user_id=student.id,
                organization_id=org.id,
                event_id=event_id,
                recorded_by_id=current_user.id,
                contribution_type=ctype,
                title=title,
                description=description,
                points=points,
            )
        )
        db.session.add(
            Notification(
                user_id=student.id,
                title=f"+{points} Contribution Points",
                message=f"{org.name} awarded you {points} points for '{title}'.",
                category="points",
                link=url_for("student.achievements"),
            )
        )
        db.session.commit()
        flash(f"Awarded {points} points to {student.full_name}.", "success")
        return redirect(url_for("organization.contributions"))

    records = (
        Contribution.query.filter_by(organization_id=org.id)
        .order_by(Contribution.awarded_at.desc())
        .all()
    )
    return render_template(
        "organization/contributions.html",
        org=org,
        events=events,
        students=students,
        contribution_types=CONTRIBUTION_TYPES,
        records=records,
    )


@org_bp.route("/certificates", methods=["GET", "POST"])
@organization_required
def certificates():
    org = _get_org()
    events = Event.query.filter_by(organization_id=org.id).order_by(Event.event_date.desc()).all()

    if request.method == "POST":
        event_id = request.form.get("event_id", type=int)
        cert_title = request.form.get("title", "Certificate of Participation").strip()
        signatory = request.form.get("signatory", current_user.full_name).strip()

        event = db.session.get(Event, event_id) if event_id else None
        if not event or event.organization_id != org.id:
            abort(403)

        attendees = Attendance.query.filter_by(event_id=event.id, status="present").all()
        if not attendees:
            flash("No verified attendees found for this event yet.", "warning")
            return redirect(url_for("organization.certificates"))

        issued_count = 0
        for att in attendees:
            exists = Certificate.query.filter_by(user_id=att.user_id, event_id=event.id).first()
            if exists:
                continue
            code = f"CS-{datetime.now().year}-{event.id:02d}{att.user_id:03d}{uuid.uuid4().hex[:4].upper()}"
            db.session.add(
                Certificate(
                    certificate_code=code,
                    user_id=att.user_id,
                    event_id=event.id,
                    organization_id=org.id,
                    title=cert_title,
                    recipient_name=att.user.full_name,
                    event_name=event.title,
                    organization_name=org.name,
                    authorized_signatory=signatory,
                )
            )
            db.session.add(
                Notification(
                    user_id=att.user_id,
                    title="New Certificate Issued!",
                    message=f"Your {cert_title} for '{event.title}' is ready to download.",
                    category="certificate",
                    link=url_for("student.certificates"),
                )
            )
            issued_count += 1

        db.session.commit()
        flash(f"Issued {issued_count} new certificate(s) for {event.title}.", "success")
        return redirect(url_for("organization.certificates"))

    issued = (
        Certificate.query.filter_by(organization_id=org.id)
        .order_by(Certificate.issue_date.desc())
        .all()
    )
    return render_template(
        "organization/certificates.html",
        org=org,
        events=events,
        certificates=issued,
    )


@org_bp.route("/certificates/<int:cert_id>/download")
@organization_required
def download_certificate(cert_id):
    org = _get_org()
    cert = db.session.get(Certificate, cert_id)
    if not cert or cert.organization_id != org.id:
        abort(403)
    pdf_buffer = generate_certificate_pdf(cert)
    return send_file(
        pdf_buffer,
        as_attachment=True,
        download_name=f"CampusSync_Certificate_{cert.certificate_code}.pdf",
        mimetype="application/pdf",
    )


@org_bp.route("/communities", methods=["GET", "POST"])
@organization_required
def communities():
    org = _get_org()
    categories = Category.query.filter_by(is_active=True).all()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        category_id = request.form.get("category_id", type=int)

        if not name or not description:
            flash("Community name and description are required.", "danger")
        elif Community.query.filter_by(name=name).first():
            flash("A community with this name already exists.", "danger")
        else:
            db.session.add(
                Community(
                    organization_id=org.id,
                    category_id=category_id,
                    name=name,
                    slug=slugify(name),
                    description=description,
                    is_active=True,
                )
            )
            db.session.commit()
            flash("Community created successfully!", "success")
            return redirect(url_for("organization.communities"))

    org_communities = Community.query.filter_by(organization_id=org.id).all()
    return render_template(
        "organization/communities.html",
        org=org,
        communities=org_communities,
        categories=categories,
    )


@org_bp.route("/settings", methods=["GET", "POST"])
@organization_required
def settings():
    org = _get_org()
    if request.method == "POST":
        new_org_name = request.form.get("name", org.name).strip()
        dup_org = Organization.query.filter(
            Organization.name == new_org_name,
            Organization.id != org.id,
        ).first()
        if dup_org:
            flash("An organization with this name already exists.", "danger")
            return render_template("organization/settings.html", org=org)

        org.name = new_org_name
        org.org_type = request.form.get("org_type", org.org_type).strip()
        org.tagline = request.form.get("tagline", "").strip()
        org.description = request.form.get("description", "").strip()
        org.website = request.form.get("website", "").strip()
        org.faculty_advisor = request.form.get("faculty_advisor", "").strip()
        current_user.full_name = request.form.get("full_name", current_user.full_name).strip()

        logo_file = request.files.get("logo")
        if logo_file and logo_file.filename:
            try:
                org.logo_url = save_uploaded_image(logo_file, subfolder="avatars", max_size=(512, 512))
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("organization/settings.html", org=org)

        db.session.commit()
        flash("Organization settings saved!", "success")
        return redirect(url_for("organization.settings"))

    return render_template("organization/settings.html", org=org)


@org_bp.route("/settings/password", methods=["POST"])
@organization_required
def change_password():
    current_pw = request.form.get("current_password", "")
    new_pw = request.form.get("new_password", "")
    confirm_pw = request.form.get("confirm_password", "")

    if not current_user.check_password(current_pw):
        flash("Current password is incorrect.", "danger")
    elif len(new_pw) < 6:
        flash("New password must be at least 6 characters long.", "danger")
    elif new_pw != confirm_pw:
        flash("New passwords do not match.", "danger")
    else:
        current_user.set_password(new_pw)
        db.session.commit()
        flash("Organization password updated successfully.", "success")

    return redirect(url_for("organization.settings"))
