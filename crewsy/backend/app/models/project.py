from sqlalchemy.dialects.postgresql import UUID, JSONB
from app import db
from app.models.base import uuid_pk, utcnow


class Project(db.Model):
    __tablename__ = "projects"

    id = uuid_pk()
    name = db.Column(db.String(255), nullable=False)
    owner_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    owner = db.relationship("User", foreign_keys=[owner_id])
    roles = db.relationship("ProjectRole", backref="project", cascade="all, delete-orphan")
    members = db.relationship("ProjectMember", backref="project", cascade="all, delete-orphan")
    groups = db.relationship("Group", backref="project", cascade="all, delete-orphan")
    invites = db.relationship("ProjectInvite", backref="project", cascade="all, delete-orphan")
    tasks = db.relationship("Task", backref="project", cascade="all, delete-orphan")
    tags = db.relationship("Tag", backref="project", cascade="all, delete-orphan")


class ProjectRole(db.Model):
    """Динамическая роль внутри проекта — команда сама придумывает названия
    ('Админ', 'Участник' и т.д.). Роль создателя проекта создаётся автоматически
    при создании проекта (имя 'Creator', permissions = все права) — это будет
    в сервисном коде на шаге 5, не здесь."""
    __tablename__ = "project_roles"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    permissions = db.Column(JSONB, nullable=False, default=list)  # ["task.create", "member.invite", ...]
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    members = db.relationship("ProjectMember", backref="role")

    __table_args__ = (
        db.UniqueConstraint("project_id", "name", name="uq_project_role_name"),
    )


class ProjectMember(db.Model):
    __tablename__ = "project_members"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id"), nullable=False)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    role_id = db.Column(UUID(as_uuid=True), db.ForeignKey("project_roles.id"), nullable=False)
    joined_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint("project_id", "user_id", name="uq_project_member"),
    )


class ProjectInvite(db.Model):
    __tablename__ = "project_invites"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id"), nullable=False)
    role_id = db.Column(UUID(as_uuid=True), db.ForeignKey("project_roles.id"), nullable=True)
    invited_by = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    token = db.Column(db.String(64), nullable=False, unique=True)
    is_used = db.Column(db.Boolean, default=False, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    role = db.relationship("ProjectRole")
    inviter = db.relationship("User")
