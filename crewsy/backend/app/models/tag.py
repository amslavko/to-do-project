"""Хештеги задач (шаг 10 — основа для рекомендаций, см. docs/ml-recommendations-plan.md).

Теги живут внутри проекта: у каждого проекта свой набор (#docker, #api, ...).
Имя хранится в нормализованном виде (без '#', в нижнем регистре), поэтому "API", "#api"
и "api" — это один тег. Связь задача <-> тег — многие-ко-многим через task_tags.
"""
from sqlalchemy.dialects.postgresql import UUID
from app import db
from app.models.base import uuid_pk, utcnow


class Tag(db.Model):
    __tablename__ = "tags"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    name = db.Column(db.String(30), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("project_id", "name", name="uq_tag_project_name"),
    )


class TaskTag(db.Model):
    __tablename__ = "task_tags"

    task_id = db.Column(UUID(as_uuid=True), db.ForeignKey("tasks.id", ondelete="CASCADE"), primary_key=True)
    tag_id = db.Column(UUID(as_uuid=True), db.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True)

    tag = db.relationship("Tag")
