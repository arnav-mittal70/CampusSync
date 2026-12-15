from datetime import datetime, timezone
from flask import Blueprint, render_template, redirect, url_for, flash, request, abort
from flask_login import current_user
from app.extensions import db
from app.models import (
    User,
    Organization,
    Event,
    Community,
    Category,
    EventRegistration,
    Attendance,
    Certificate,
    Contribution,
)
from app.utils.decorators import admin_required
from app.services.analytics_service import get_admin_platform_charts
from app.services.qr_service import slugify

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    stats = {
        "students": User.query.filter_by(role="student").count(),
        "organizations": Organization.query.count(),
        "verified_orgs": Organization.query.filter_by(is_verified=True).count(),
        "events": Event.query.count(),
        "registrations": EventRegistration.query.filter(
            EventRegistration.status.in_(["approved", "pending"])
        ).count(),
        "attendance": Attendance.query.filter_by(status="present").count(),
        "certificates": Certificate.query.count(),
        "communities": Community.query.count(),
    }
    pending_orgs = Organization.query.filter_by(is_verified=False).all()
    recent_events = Event.query.order_by(Event.created_at.desc()).limit(6).all()
    charts = get_admin_platform_charts()
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        pending_orgs=pending_orgs,
        recent_events=recent_events,
        charts=charts,
    )


@admin_bp.route("/users")
@admin_required
def users():
    role_filter = request.args.get("role", "").strip()
    query = User.query
    if role_filter in ("student", "organization", "admin"):
        query = query.filter_by(role=role_filter)
    users_list = query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=users_list, role_filter=role_filter)


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@admin_required
def toggle_user_active(user_id):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot deactivate your own admin account.", "warning")
        return redirect(url_for("admin.users"))
    user.is_active = not user.is_active
    db.session.commit()
    state = "activated" if user.is_active else "deactivated"
    flash(f"User {user.full_name} has been {state}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/organizations")
@admin_required
def organizations():
    orgs = Organization.query.order_by(Organization.created_at.desc()).all()
    return render_template("admin/organizations.html", organizations=orgs)


@admin_bp.route("/organizations/<int:org_id>/verify", methods=["POST"])
@admin_required
def toggle_verify_org(org_id):
    org = db.session.get(Organization, org_id)
    if not org:
        abort(404)
    org.is_verified = not org.is_verified
    org.verified_at = datetime.now(timezone.utc) if org.is_verified else None
    from app.models import Notification
    db.session.add(
        Notification(
            user_id=org.user_id,
            title="Organization Verified!" if org.is_verified else "Organization Verification Revoked",
            message=(
                f"'{org.name}' has been verified by an administrator. You can now create and publish events."
                if org.is_verified
                else f"Verification for '{org.name}' was revoked by an administrator."
            ),
            category="success" if org.is_verified else "warning",
            link="/organization/dashboard",
        )
    )
    db.session.commit()
    state = "verified" if org.is_verified else "unverified"
    flash(f"Organization '{org.name}' is now {state}.", "success")
    return redirect(request.referrer or url_for("admin.organizations"))


@admin_bp.route("/events")
@admin_required
def events():
    events_list = Event.query.order_by(Event.event_date.desc()).all()
    return render_template("admin/events.html", events=events_list)


@admin_bp.route("/events/<int:event_id>/delete", methods=["POST"])
@admin_required
def delete_event(event_id):
    ev = db.session.get(Event, event_id)
    if not ev:
        abort(404)
    db.session.delete(ev)
    db.session.commit()
    flash("Event removed by administrator.", "info")
    return redirect(url_for("admin.events"))


@admin_bp.route("/communities")
@admin_required
def communities():
    communities_list = Community.query.order_by(Community.created_at.desc()).all()
    return render_template("admin/communities.html", communities=communities_list)


@admin_bp.route("/communities/<int:community_id>/toggle", methods=["POST"])
@admin_required
def toggle_community(community_id):
    comm = db.session.get(Community, community_id)
    if not comm:
        abort(404)
    comm.is_active = not comm.is_active
    db.session.commit()
    flash(f"Community '{comm.name}' updated.", "success")
    return redirect(url_for("admin.communities"))


@admin_bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        icon = request.form.get("icon", "bi-stars").strip()
        color = request.form.get("color", "#4F46E5").strip()
        description = request.form.get("description", "").strip()
        if not name:
            flash("Category name is required.", "danger")
        elif Category.query.filter_by(name=name).first():
            flash("Category already exists.", "warning")
        else:
            db.session.add(
                Category(
                    name=name,
                    slug=slugify(name),
                    icon=icon or "bi-stars",
                    color=color or "#4F46E5",
                    description=description,
                )
            )
            db.session.commit()
            flash(f"Category '{name}' created.", "success")
            return redirect(url_for("admin.categories"))

    cats = Category.query.order_by(Category.name.asc()).all()
    return render_template("admin/categories.html", categories=cats)


@admin_bp.route("/categories/<int:category_id>/edit", methods=["POST"])
@admin_required
def edit_category(category_id):
    cat = db.session.get(Category, category_id)
    if not cat:
        abort(404)

    name = request.form.get("name", "").strip()
    icon = request.form.get("icon", "bi-stars").strip() or "bi-stars"
    color = request.form.get("color", "#4F46E5").strip() or "#4F46E5"
    description = request.form.get("description", "").strip()

    if not name:
        flash("Category name is required.", "danger")
        return redirect(url_for("admin.categories"))

    dup = Category.query.filter(Category.name == name, Category.id != cat.id).first()
    if dup:
        flash("Another category with this name already exists.", "warning")
        return redirect(url_for("admin.categories"))

    cat.name = name
    cat.icon = icon
    cat.color = color
    cat.description = description
    db.session.commit()
    flash(f"Category '{cat.name}' updated.", "success")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/categories/<int:category_id>/toggle", methods=["POST"])
@admin_required
def toggle_category(category_id):
    cat = db.session.get(Category, category_id)
    if not cat:
        abort(404)
    cat.is_active = not cat.is_active
    db.session.commit()
    state = "activated" if cat.is_active else "deactivated"
    flash(f"Category '{cat.name}' {state}.", "info")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/categories/<int:category_id>/delete", methods=["POST"])
@admin_required
def delete_category(category_id):
    cat = db.session.get(Category, category_id)
    if not cat:
        abort(404)

    event_count = Event.query.filter_by(category_id=cat.id).count()
    comm_count = Community.query.filter_by(category_id=cat.id).count()
    if event_count > 0 or comm_count > 0:
        flash(
            f"Cannot delete '{cat.name}' because {event_count} event(s) and {comm_count} community(ies) depend on it. Deactivate it instead.",
            "danger",
        )
        return redirect(url_for("admin.categories"))

    name = cat.name
    db.session.delete(cat)
    db.session.commit()
    flash(f"Category '{name}' deleted.", "info")
    return redirect(url_for("admin.categories"))


@admin_bp.route("/registrations")
@admin_required
def registrations():
    regs = EventRegistration.query.order_by(EventRegistration.registered_at.desc()).limit(100).all()
    return render_template("admin/registrations.html", registrations=regs)


@admin_bp.route("/analytics")
@admin_required
def analytics():
    charts = get_admin_platform_charts()
    total_points = db.session.query(db.func.coalesce(db.func.sum(Contribution.points), 0)).scalar()
    return render_template("admin/analytics.html", charts=charts, total_points=total_points)
