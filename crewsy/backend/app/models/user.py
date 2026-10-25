from app import db
from app.models.base import uuid_pk, utcnow


class User(db.Model):
    __tablename__ = "users"

    id = uuid_pk()
    username = db.Column(db.String(80), nullable=False, unique=True)
    email = db.Column(db.String(255), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def __repr__(self):
        return f"<User {self.username}>"
