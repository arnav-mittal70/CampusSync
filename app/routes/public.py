import os
from datetime import datetime, timezone
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    send_file,
    send_from_directory,
    current_app,
)
from flask_login import current_user, login_required
from app.extensions import db
from app.models import (
    Event,
    Category,
    Community,
    Organization,
    User,
    StudentProfile,
    EventRegistration,
    Attendance,
    Certificate,
    Contribution,
    Notification,
)
from app.services.points_service import get_achievement_level, get_student_badges, get_leaderboard
from app.services.qr_service import generate_qr_bytes

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    upcoming_events = (
        Event.query.filter(Event.status.in_(["upcoming", "ongoing"]))
        .order_by(Event.event_date.asc())
        .limit(6)
        .all()
    )
    communities = Community.query.filter_by(is_active=True).limit(4).all()
    categories = Category.query.filter_by(is_active=True).all()
    stats = {
        "students": User.query.filter_by(role="student", is_active=True).count(),
        "organizations": Organization.query.filter_by(is_verified=True).count(),
        "events": Event.query.count(),
        "certificates": Certificate.query.count(),
    }
    return render_template(
        "public/index.html",
        upcoming_events=upcoming_events,
        communities=communities,
        categories=categories,
        stats=stats,
    )


@public_bp.route("/events")
def events():
    q = request.args.get("q", "").strip()
    cat_slug = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()

    query = Event.query
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            db.or_(Event.title.ilike(like_q), Event.description.ilike(like_q), Event.venue.ilike(like_q))
        )
    if cat_slug:
        cat = Category.query.filter_by(slug=cat_slug).first()
        if cat:
            query = query.filter(Event.category_id == cat.id)
    if status in ("upcoming", "ongoing", "completed"):
        query = query.filter(Event.status == status)

    events_list = query.order_by(Event.event_date.asc()).all()
    categories = Category.query.filter_by(is_active=True).all()
    return render_template(
        "public/events.html",
        events=events_list,
        categories=categories,
        selected_category=cat_slug,
        selected_status=status,
        search_query=q,
    )


@public_bp.route("/events/<slug>")
def event_detail(slug):
    event = Event.query.filter_by(slug=slug).first_or_404()
    registration = None
    attendance = None
    if current_user.is_authenticated and current_user.is_student:
        registration = EventRegistration.query.filter_by(
            event_id=event.id, user_id=current_user.id
        ).first()
        attendance = Attendance.query.filter_by(
            event_id=event.id, user_id=current_user.id
        ).first()
    related_events = (
        Event.query.filter(Event.id != event.id, Event.category_id == event.category_id)
        .order_by(Event.event_date.asc())
        .limit(3)
        .all()
    )
    return render_template(
        "public/event_detail.html",
        event=event,
        registration=registration,
        attendance=attendance,
        related_events=related_events,
    )


@public_bp.route("/communities")
def communities():
    cat_slug = request.args.get("category", "").strip()
    q = request.args.get("q", "").strip()

    query = Community.query.filter_by(is_active=True)
    if q:
        query = query.filter(
            db.or_(Community.name.ilike(f"%{q}%"), Community.description.ilike(f"%{q}%"))
        )
    if cat_slug:
        cat = Category.query.filter_by(slug=cat_slug).first()
        if cat:
            query = query.filter(Community.category_id == cat.id)

    communities_list = query.order_by(Community.name.asc()).all()
    categories = Category.query.filter_by(is_active=True).all()
    return render_template(
        "public/communities.html",
        communities=communities_list,
        categories=categories,
        selected_category=cat_slug,
        search_query=q,
    )


@public_bp.route("/communities/<slug>")
def community_detail(slug):
    community = Community.query.filter_by(slug=slug, is_active=True).first_or_404()
    is_member = (
        community.has_member(current_user.id)
        if current_user.is_authenticated and current_user.is_student
        else False
    )
    community_events = (
        Event.query.filter_by(community_id=community.id)
        .order_by(Event.event_date.asc())
        .all()
    )
    return render_template(
        "public/community_detail.html",
        community=community,
        is_member=is_member,
        community_events=community_events,
    )


@public_bp.route("/portfolio/<slug>")
def portfolio(slug):
    profile = StudentProfile.query.filter_by(portfolio_slug=slug).first_or_404()
    student = profile.user
    if not student.is_active:
        abort(404)

    attendances = (
        Attendance.query.filter_by(user_id=student.id, status="present")
        .order_by(Attendance.verified_at.desc())
        .all()
    )
    contributions = (
        Contribution.query.filter_by(user_id=student.id)
        .order_by(Contribution.awarded_at.desc())
        .all()
    )
    certificates = (
        Certificate.query.filter_by(user_id=student.id)
        .order_by(Certificate.issue_date.desc())
        .all()
    )
    points = student.total_points
    level_info = get_achievement_level(points)
    badges = get_student_badges(student)

    return render_template(
        "public/portfolio.html",
        student=student,
        profile=profile,
        attendances=attendances,
        contributions=contributions,
        certificates=certificates,
        points=points,
        level_info=level_info,
        badges=badges,
    )


@public_bp.route("/verify-certificate", methods=["GET", "POST"])
def verify_certificate():
    code = (request.values.get("code") or "").strip().upper()
    certificate = None
    searched = False
    if code:
        searched = True
        certificate = Certificate.query.filter_by(certificate_code=code).first()
    return render_template(
        "public/verify_certificate.html",
        code=code,
        certificate=certificate,
        searched=searched,
    )


@public_bp.route("/leaderboard")
def leaderboard():
    leaders = get_leaderboard(limit=25)
    return render_template("public/leaderboard.html", leaders=leaders)


@public_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(request.referrer or url_for("public.index"))


@public_bp.route("/events/<int:event_id>/qr.png")
def event_qr_image(event_id):
    """Serve event QR check-in image dynamically in-memory (serverless-safe)."""
    event = db.session.get(Event, event_id)
    if not event:
        abort(404)
    checkin_url = url_for("student.qr_checkin", token=event.qr_token, _external=True)
    buf = generate_qr_bytes(checkin_url)
    response = send_file(buf, mimetype="image/png")
    response.headers["Cache-Control"] = "no-store"
    return response


@public_bp.route("/media/<path:filepath>")
def media_file(filepath):
    """Serve uploaded media from UPLOAD_FOLDER with fallback to static folder."""
    rel = filepath.lstrip("/")
    if rel.startswith("uploads/"):
        rel = rel[len("uploads/"):]
    upload_root = os.path.abspath(current_app.config["UPLOAD_FOLDER"])
    candidate = os.path.abspath(os.path.join(upload_root, rel))
    if candidate.startswith(upload_root) and os.path.isfile(candidate):
        return send_from_directory(upload_root, rel)

    static_root = os.path.abspath(current_app.static_folder)
    static_rel = f"uploads/{rel}"
    static_candidate = os.path.abspath(os.path.join(static_root, static_rel))
    if static_candidate.startswith(static_root) and os.path.isfile(static_candidate):
        return send_from_directory(static_root, static_rel)

    abort(404)
