from datetime import datetime, timezone
import uuid
from app.extensions import db
from app.models.user import utcnow


class Event(db.Model):
    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(
        db.Integer, db.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    community_id = db.Column(
        db.Integer, db.ForeignKey("communities.id", ondelete="SET NULL"), nullable=True
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    title = db.Column(db.String(180), nullable=False, index=True)
    slug = db.Column(db.String(200), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    venue = db.Column(db.String(180), nullable=False)
    banner_url = db.Column(db.String(255), nullable=True)
    event_date = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    end_date = db.Column(db.DateTime(timezone=True), nullable=True)
    registration_deadline = db.Column(db.DateTime(timezone=True), nullable=False)
    max_participants = db.Column(db.Integer, nullable=False, default=100)
    is_registration_open = db.Column(db.Boolean, nullable=False, default=True)
    requires_approval = db.Column(db.Boolean, nullable=False, default=False)
    status = db.Column(db.String(30), nullable=False, default="upcoming", index=True)
    qr_token = db.Column(
        db.String(64), unique=True, nullable=False, default=lambda: uuid.uuid4().hex
    )
    qr_active = db.Column(db.Boolean, nullable=False, default=False)
    qr_code_path = db.Column(db.String(255), nullable=True)
    points_value = db.Column(db.Integer, nullable=False, default=20)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organization = db.relationship("Organization", back_populates="events")
    community = db.relationship("Community", back_populates="events")
    category = db.relationship("Category", back_populates="events")
    registrations = db.relationship(
        "EventRegistration", back_populates="event", cascade="all, delete-orphan"
    )
    attendances = db.relationship(
        "Attendance", back_populates="event", cascade="all, delete-orphan"
    )
    contributions = db.relationship("Contribution", back_populates="event")
    certificates = db.relationship(
        "Certificate", back_populates="event", cascade="all, delete-orphan"
    )

    @property
    def active_registrations_count(self) -> int:
        return sum(1 for r in self.registrations if r.status in ("approved", "pending"))

    @property
    def approved_registrations_count(self) -> int:
        return sum(1 for r in self.registrations if r.status == "approved")

    @property
    def spots_left(self) -> int:
        return max(0, self.max_participants - self.active_registrations_count)

    @property
    def is_full(self) -> bool:
        return self.active_registrations_count >= self.max_participants

    @property
    def is_deadline_passed(self) -> bool:
        deadline = self.registration_deadline
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) > deadline

    @property
    def can_register(self) -> bool:
        return (
            self.is_registration_open
            and self.status in ("upcoming", "ongoing")
            and not self.is_full
            and not self.is_deadline_passed
        )

    @property
    def attendance_count(self) -> int:
        return sum(1 for a in self.attendances if a.status == "present")

    def __repr__(self) -> str:
        return f"<Event {self.title}>"


class EventRegistration(db.Model):
    __tablename__ = "event_registrations"
    __table_args__ = (
        db.UniqueConstraint("event_id", "user_id", name="uq_event_user_registration"),
    )

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = db.Column(db.String(20), nullable=False, default="approved", index=True)
    notes = db.Column(db.String(300), nullable=True)
    registered_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    event = db.relationship("Event", back_populates="registrations")
    user = db.relationship("User", back_populates="registrations")

    def __repr__(self) -> str:
        return f"<EventRegistration event={self.event_id} user={self.user_id} status={self.status}>"


class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (
        db.UniqueConstraint("event_id", "user_id", name="uq_event_user_attendance"),
    )

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    marked_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    method = db.Column(db.String(20), nullable=False, default="manual")
    status = db.Column(db.String(20), nullable=False, default="present")
    verified_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    notes = db.Column(db.String(255), nullable=True)

    event = db.relationship("Event", back_populates="attendances")
    user = db.relationship("User", foreign_keys=[user_id], back_populates="attendances")
    marked_by = db.relationship("User", foreign_keys=[marked_by_id])

    def __repr__(self) -> str:
        return f"<Attendance event={self.event_id} user={self.user_id} ({self.method})>"
