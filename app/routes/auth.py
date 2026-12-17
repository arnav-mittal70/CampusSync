from urllib.parse import urlparse
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, current_user, login_required
from app.extensions import db
from app.models import User, StudentProfile, Organization, Notification
from app.services.qr_service import slugify

auth_bp = Blueprint("auth", __name__)


def _redirect_for_role(user: User):
    if user.is_admin:
        return redirect(url_for("admin.dashboard"))
    if user.is_organization:
        return redirect(url_for("organization.dashboard"))
    return redirect(url_for("student.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return _redirect_for_role(current_user)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        if not email or not password:
            flash("Please enter both email and password.", "danger")
            return render_template("auth/login.html")

        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("auth/login.html")

        if not user.is_active:
            flash("Your account is currently deactivated. Contact an administrator.", "danger")
            return render_template("auth/login.html")

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page:
            parsed = urlparse(next_page)
            if (
                not parsed.scheme
                and not parsed.netloc
                and next_page.startswith("/")
                and not next_page.startswith("//")
            ):
                return redirect(next_page)
        return _redirect_for_role(user)

    return render_template("auth/login.html")


@auth_bp.route("/register/student", methods=["GET", "POST"])
def register_student():
    if current_user.is_authenticated:
        return _redirect_for_role(current_user)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        student_id = request.form.get("student_id_number", "").strip()
        department = request.form.get("department", "").strip()
        year_of_study = request.form.get("year_of_study", "").strip()
        college_name = request.form.get("college_name", "").strip() or "CampusSync University"

        errors = []
        if len(full_name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if "@" not in email or "." not in email:
            errors.append("Please provide a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")
        if student_id and StudentProfile.query.filter_by(student_id_number=student_id).first():
            errors.append("That Student ID is already registered.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/register_student.html")

        user = User(email=email, full_name=full_name, role="student", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        profile = StudentProfile(
            user_id=user.id,
            student_id_number=student_id or None,
            college_name=college_name,
            department=department,
            year_of_study=year_of_study,
            portfolio_slug=slugify(full_name),
        )
        db.session.add(profile)
        db.session.add(
            Notification(
                user_id=user.id,
                title="Welcome to CampusSync!",
                message="Complete your student profile and explore upcoming campus events.",
                category="info",
                link="/student/profile",
            )
        )
        db.session.commit()

        login_user(user)
        flash("Student account created successfully! Welcome to CampusSync.", "success")
        return redirect(url_for("student.dashboard"))

    return render_template("auth/register_student.html")


@auth_bp.route("/register/organization", methods=["GET", "POST"])
def register_organization():
    if current_user.is_authenticated:
        return _redirect_for_role(current_user)

    if request.method == "POST":
        org_name = request.form.get("org_name", "").strip()
        org_type = request.form.get("org_type", "Student Club").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        tagline = request.form.get("tagline", "").strip()
        description = request.form.get("description", "").strip()
        faculty_advisor = request.form.get("faculty_advisor", "").strip()

        errors = []
        if len(org_name) < 2:
            errors.append("Organization name is required.")
        if len(full_name) < 2:
            errors.append("Coordinator full name is required.")
        if "@" not in email or "." not in email:
            errors.append("Please provide a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")
        if Organization.query.filter_by(name=org_name).first():
            errors.append("An organization with this name is already registered.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/register_organization.html")

        user = User(email=email, full_name=full_name, role="organization", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        org = Organization(
            user_id=user.id,
            name=org_name,
            org_type=org_type,
            tagline=tagline,
            description=description,
            contact_email=email,
            faculty_advisor=faculty_advisor,
            is_verified=False,
        )
        db.session.add(org)
        db.session.add(
            Notification(
                user_id=user.id,
                title="Organization Pending Verification",
                message="Your organization profile is created. An administrator must verify your organization before you can publish events.",
                category="info",
                link="/organization/settings",
            )
        )
        db.session.commit()

        login_user(user)
        flash("Organization registered! Pending admin verification before you can publish events.", "info")
        return redirect(url_for("organization.dashboard"))

    return render_template("auth/register_organization.html")


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("public.index"))
