from app.extensions import db
from app.models.user import utcnow


class Community(db.Model):
    __tablename__ = "communities"

    id = db.Column(db.Integer, primary_key=True)
    organization_id = db.Column(
        db.Integer, db.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    name = db.Column(db.String(140), unique=True, nullable=False, index=True)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    cover_image = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    organization = db.relationship("Organization", back_populates="communities")
    category = db.relationship("Category", back_populates="communities")
    members = db.relationship(
        "CommunityMember", back_populates="community", cascade="all, delete-orphan"
    )
    events = db.relationship("Event", back_populates="community")

    @property
    def member_count(self) -> int:
        return len(self.members)

    def has_member(self, user_id: int) -> bool:
        return any(m.user_id == user_id for m in self.members)

    def __repr__(self) -> str:
        return f"<Community {self.name}>"


class CommunityMember(db.Model):
    __tablename__ = "community_members"
    __table_args__ = (
        db.UniqueConstraint("community_id", "user_id", name="uq_community_member"),
    )

    id = db.Column(db.Integer, primary_key=True)
    community_id = db.Column(
        db.Integer, db.ForeignKey("communities.id", ondelete="CASCADE"), nullable=False
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role = db.Column(db.String(30), nullable=False, default="member")
    joined_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    community = db.relationship("Community", back_populates="members")
    user = db.relationship("User", back_populates="community_memberships")

    def __repr__(self) -> str:
        return f"<CommunityMember community={self.community_id} user={self.user_id}>"
