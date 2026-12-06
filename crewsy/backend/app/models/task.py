from sqlalchemy.dialects.postgresql import UUID
from app import db
from app.models.base import uuid_pk, utcnow


class Task(db.Model):
    __tablename__ = "tasks"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id"), nullable=False)
    group_id = db.Column(UUID(as_uuid=True), db.ForeignKey("groups.id"), nullable=True)
    created_by = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="todo")       # todo | in_progress | done
    priority = db.Column(db.String(20), nullable=False, default="medium")   # low | medium | high | critical
    due_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)

    creator = db.relationship("User")
    assignees = db.relationship("TaskAssignee", backref="task", cascade="all, delete-orphan")
    comments = db.relationship("Comment", backref="task", cascade="all, delete-orphan")
    # шаг 10: хештеги и история статусов (данные для рекомендаций)
    tag_links = db.relationship("TaskTag", backref="task", cascade="all, delete-orphan")
    status_events = db.relationship("TaskStatusEvent", backref="task", cascade="all, delete-orphan",
                                    order_by="TaskStatusEvent.created_at")


class TaskAssignee(db.Model):
    __tablename__ = "task_assignees"

    id = uuid_pk()
    task_id = db.Column(UUID(as_uuid=True), db.ForeignKey("tasks.id"), nullable=False)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    assigned_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint("task_id", "user_id", name="uq_task_assignee"),
    )


class TaskStatusEvent(db.Model):
    """История статусов задачи (шаг 10): кто и когда перевёл задачу из from_status в to_status.
    Создание задачи — событие с from_status = NULL. По этим событиям потом считается,
    сколько времени человек работал над задачей (in_progress -> done) и сколько раз её переоткрывали."""
    __tablename__ = "task_status_events"

    id = uuid_pk()
    task_id = db.Column(UUID(as_uuid=True), db.ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    from_status = db.Column(db.String(20), nullable=True)
    to_status = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User")
