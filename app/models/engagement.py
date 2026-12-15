from app.extensions import db
from app.models.user import utcnow


class Contribution(db.Model):
    __tablename__ = "contributions"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id = db.Column(
        db.Integer, db.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    contribution_type = db.Column(db.String(40), nullable=False, default="volunteer")
    title = db.Column(db.String(160), nullable=False)
    description = db.Column(db.Text, nullable=True)
    points = db.Column(db.Integer, nullable=False, default=10)
    awarded_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", foreign_keys=[user_id], back_populates="contributions")
    organization = db.relationship("Organization", back_populates="contributions")
    event = db.relationship("Event", back_populates="contributions")
    recorded_by = db.relationship("User", foreign_keys=[recorded_by_id])

    def __repr__(self) -> str:
        return f"<Contribution user={self.user_id} +{self.points}pts>"


class Certificate(db.Model):
    __tablename__ = "certificates"
    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_certificate_user_event"),
    )

    id = db.Column(db.Integer, primary_key=True)
    certificate_code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_id = db.Column(
        db.Integer, db.ForeignKey("events.id", ondelete="CASCADE"), nullable=False, index=True
    )
    organization_id = db.Column(
        db.Integer, db.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    title = db.Column(db.String(180), nullable=False, default="Certificate of Participation")
    recipient_name = db.Column(db.String(120), nullable=False)
    event_name = db.Column(db.String(180), nullable=False)
    organization_name = db.Column(db.String(150), nullable=False)
    authorized_signatory = db.Column(db.String(120), nullable=False, default="Event Coordinator")
    issue_date = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="certificates")
    event = db.relationship("Event", back_populates="certificates")
    organization = db.relationship("Organization", back_populates="certificates")

    def __repr__(self) -> str:
        return f"<Certificate {self.certificate_code}>"


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = db.Column(db.String(140), nullable=False)
    message = db.Column(db.String(320), nullable=False)
    category = db.Column(db.String(30), nullable=False, default="info")
    link = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification user={self.user_id} read={self.is_read}>"
