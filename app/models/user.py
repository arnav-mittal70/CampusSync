from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app.extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student", index=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    avatar_url = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships
    student_profile = db.relationship(
        "StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    organization = db.relationship(
        "Organization", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    registrations = db.relationship(
        "EventRegistration", back_populates="user", cascade="all, delete-orphan"
    )
    attendances = db.relationship(
        "Attendance",
        foreign_keys="Attendance.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    contributions = db.relationship(
        "Contribution",
        foreign_keys="Contribution.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    certificates = db.relationship(
        "Certificate", back_populates="user", cascade="all, delete-orphan"
    )
    notifications = db.relationship(
        "Notification", back_populates="user", cascade="all, delete-orphan"
    )
    community_memberships = db.relationship(
        "CommunityMember", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_student(self) -> bool:
        return self.role == "student"

    @property
    def is_organization(self) -> bool:
        return self.role == "organization"

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def total_points(self) -> int:
        return sum(c.points for c in self.contributions)

    @property
    def initials(self) -> str:
        parts = [p for p in self.full_name.strip().split() if p]
        if not parts:
            return "U"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class StudentProfile(db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    student_id_number = db.Column(db.String(50), unique=True, nullable=True)
    college_name = db.Column(db.String(150), nullable=True, default="CampusSync University")
    department = db.Column(db.String(120), nullable=True)
    year_of_study = db.Column(db.String(40), nullable=True)
    graduation_year = db.Column(db.Integer, nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    skills = db.Column(db.String(500), nullable=True)
    interests = db.Column(db.String(500), nullable=True)
    linkedin_url = db.Column(db.String(255), nullable=True)
    github_url = db.Column(db.String(255), nullable=True)
    portfolio_slug = db.Column(db.String(120), unique=True, nullable=True, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="student_profile")

    @property
    def skills_list(self) -> list[str]:
        if not self.skills:
            return []
        return [s.strip() for s in self.skills.split(",") if s.strip()]

    @property
    def interests_list(self) -> list[str]:
        if not self.interests:
            return []
        return [i.strip() for i in self.interests.split(",") if i.strip()]

    @property
    def completion_percentage(self) -> int:
        fields = [
            self.student_id_number,
            self.college_name,
            self.department,
            self.year_of_study,
            self.phone,
            self.bio,
            self.skills,
            self.interests,
            self.user.avatar_url if self.user else None,
            self.linkedin_url or self.github_url,
        ]
        filled = sum(1 for f in fields if f and str(f).strip())
        return int((filled / len(fields)) * 100)

    def __repr__(self) -> str:
        return f"<StudentProfile user_id={self.user_id}>"


class Organization(db.Model):
    __tablename__ = "organizations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    name = db.Column(db.String(150), unique=True, nullable=False, index=True)
    org_type = db.Column(db.String(60), nullable=False, default="Student Club")
    tagline = db.Column(db.String(200), nullable=True)
    description = db.Column(db.Text, nullable=True)
    logo_url = db.Column(db.String(255), nullable=True)
    website = db.Column(db.String(255), nullable=True)
    contact_email = db.Column(db.String(150), nullable=True)
    faculty_advisor = db.Column(db.String(120), nullable=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    verified_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="organization")
    events = db.relationship("Event", back_populates="organization", cascade="all, delete-orphan")
    communities = db.relationship(
        "Community", back_populates="organization", cascade="all, delete-orphan"
    )
    contributions = db.relationship(
        "Contribution", back_populates="organization", cascade="all, delete-orphan"
    )
    certificates = db.relationship(
        "Certificate", back_populates="organization", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Organization {self.name}>"


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(90), unique=True, nullable=False, index=True)
    icon = db.Column(db.String(60), nullable=False, default="bi-stars")
    color = db.Column(db.String(30), nullable=False, default="#4F46E5")
    description = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    events = db.relationship("Event", back_populates="category")
    communities = db.relationship("Community", back_populates="category")

    def __repr__(self) -> str:
        return f"<Category {self.name}>"
