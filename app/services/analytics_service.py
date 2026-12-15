from collections import defaultdict
from sqlalchemy import func
from app.extensions import db
from app.models import Event, EventRegistration, Attendance, Contribution, Category, User, Organization


def get_student_participation_chart(user_id: int) -> dict:
    """Return monthly attendance & points series for student dashboard Chart.js."""
    attendances = Attendance.query.filter_by(user_id=user_id, status="present").all()
    contributions = Contribution.query.filter_by(user_id=user_id).all()

    att_by_month = defaultdict(int)
    pts_by_month = defaultdict(int)

    for att in attendances:
        label = att.verified_at.strftime("%b %Y")
        att_by_month[label] += 1

    for contrib in contributions:
        label = contrib.awarded_at.strftime("%b %Y")
        pts_by_month[label] += contrib.points

    labels = sorted(set(list(att_by_month.keys()) + list(pts_by_month.keys())))
    if not labels:
        labels = ["No Activity"]
    return {
        "labels": labels,
        "attendance": [att_by_month.get(l, 0) for l in labels],
        "points": [pts_by_month.get(l, 0) for l in labels],
    }


def get_organization_performance_chart(organization_id: int) -> dict:
    """Return registrations vs attendance per event for organization dashboard Chart.js."""
    events = (
        Event.query.filter_by(organization_id=organization_id)
        .order_by(Event.event_date.desc())
        .limit(7)
        .all()
    )
    events = list(reversed(events))
    return {
        "labels": [e.title[:22] + ("…" if len(e.title) > 22 else "") for e in events],
        "registrations": [e.active_registrations_count for e in events],
        "attendance": [e.attendance_count for e in events],
    }


def get_admin_platform_charts() -> dict:
    """Return category distribution and role breakdown for Admin analytics."""
    cat_rows = (
        db.session.query(Category.name, func.count(Event.id))
        .outerjoin(Event, Event.category_id == Category.id)
        .group_by(Category.id)
        .all()
    )
    return {
        "category_labels": [r[0] for r in cat_rows],
        "category_counts": [int(r[1]) for r in cat_rows],
        "student_count": User.query.filter_by(role="student").count(),
        "org_count": Organization.query.count(),
        "reg_approved": EventRegistration.query.filter_by(status="approved").count(),
        "reg_pending": EventRegistration.query.filter_by(status="pending").count(),
        "reg_cancelled": EventRegistration.query.filter_by(status="cancelled").count(),
    }
