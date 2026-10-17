from sqlalchemy.dialects.postgresql import UUID
from app import db
from app.models.base import uuid_pk, utcnow


class Comment(db.Model):
    __tablename__ = "comments"

    id = uuid_pk()
    task_id = db.Column(UUID(as_uuid=True), db.ForeignKey("tasks.id"), nullable=False)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    author = db.relationship("User")
