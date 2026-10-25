from sqlalchemy.dialects.postgresql import UUID, JSONB
from app import db
from app.models.base import uuid_pk, utcnow


class Group(db.Model):
    __tablename__ = "groups"

    id = uuid_pk()
    project_id = db.Column(UUID(as_uuid=True), db.ForeignKey("projects.id"), nullable=False)
    created_by = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    creator = db.relationship("User")
    roles = db.relationship("GroupRole", backref="group", cascade="all, delete-orphan")
    members = db.relationship("GroupMember", backref="group", cascade="all, delete-orphan")
    invites = db.relationship("GroupInvite", backref="group", cascade="all, delete-orphan")
    tasks = db.relationship("Task", backref="group")

    __table_args__ = (
        db.UniqueConstraint("project_id", "name", name="uq_group_name_per_project"),
    )


class GroupRole(db.Model):
    """Динамическая роль внутри группы — например 'Главный разработчик', 'Помощник'.
    Та же модель, что и ProjectRole, но привязана к группе — права группового
    админа (CRUD задач своей группы) выдаются через permissions этой роли."""
    __tablename__ = "group_roles"

    id = uuid_pk()
    group_id = db.Column(UUID(as_uuid=True), db.ForeignKey("groups.id"), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    permissions = db.Column(JSONB, nullable=False, default=list)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    members = db.relationship("GroupMember", backref="role")

    __table_args__ = (
        db.UniqueConstraint("group_id", "name", name="uq_group_role_name"),
    )


class GroupMember(db.Model):
    __tablename__ = "group_members"

    id = uuid_pk()
    group_id = db.Column(UUID(as_uuid=True), db.ForeignKey("groups.id"), nullable=False)
    user_id = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    role_id = db.Column(UUID(as_uuid=True), db.ForeignKey("group_roles.id"), nullable=False)
    joined_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint("group_id", "user_id", name="uq_group_member"),
    )


class GroupInvite(db.Model):
    __tablename__ = "group_invites"

    id = uuid_pk()
    group_id = db.Column(UUID(as_uuid=True), db.ForeignKey("groups.id"), nullable=False)
    role_id = db.Column(UUID(as_uuid=True), db.ForeignKey("group_roles.id"), nullable=True)
    invited_by = db.Column(UUID(as_uuid=True), db.ForeignKey("users.id"), nullable=False)
    token = db.Column(db.String(64), nullable=False, unique=True)
    is_used = db.Column(db.Boolean, default=False, nullable=False)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    role = db.relationship("GroupRole")
    inviter = db.relationship("User")
