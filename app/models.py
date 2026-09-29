import uuid
from datetime import datetime
from app import db


def gen_uuid():
    return str(uuid.uuid4())


class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Project(db.Model):
    __tablename__ = 'projects'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    owner_id = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class ProjectRole(db.Model):
    __tablename__ = 'project_roles'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    project_id = db.Column(db.String, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    name = db.Column(db.String(50), nullable=False)
    permissions = db.Column(db.Text)


class ProjectMember(db.Model):
    __tablename__ = 'project_members'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    project_id = db.Column(db.String, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role_id = db.Column(db.String, db.ForeignKey('project_roles.id', ondelete='SET NULL'))
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('project_id', 'user_id'),)


class Group(db.Model):
    __tablename__ = 'groups'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    project_id = db.Column(db.String, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    created_by = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    name = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class GroupMember(db.Model):
    __tablename__ = 'group_members'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    group_id = db.Column(db.String, db.ForeignKey('groups.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    role = db.Column(db.String(50), default='member')
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('group_id', 'user_id'),)


class ProjectInvite(db.Model):
    __tablename__ = 'project_invites'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    project_id = db.Column(db.String, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    invited_by = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token = db.Column(db.Text, unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False)


class GroupInvite(db.Model):
    __tablename__ = 'group_invites'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    group_id = db.Column(db.String, db.ForeignKey('groups.id', ondelete='CASCADE'), nullable=False)
    invited_by = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token = db.Column(db.Text, unique=True, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    is_used = db.Column(db.Boolean, default=False)


class Task(db.Model):
    __tablename__ = 'tasks'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    project_id = db.Column(db.String, db.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False)
    group_id = db.Column(db.String, db.ForeignKey('groups.id', ondelete='SET NULL'))
    created_by = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(30), default='todo')
    priority = db.Column(db.String(20), default='medium')
    due_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime)


class TaskAssignee(db.Model):
    __tablename__ = 'task_assignees'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    task_id = db.Column(db.String, db.ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    assigned_at = db.Column(db.DateTime, default=datetime.utcnow)
    __table_args__ = (db.UniqueConstraint('task_id', 'user_id'),)


class Comment(db.Model):
    __tablename__ = 'comments'
    id = db.Column(db.String, primary_key=True, default=gen_uuid)
    task_id = db.Column(db.String, db.ForeignKey('tasks.id', ondelete='CASCADE'), nullable=False)
    user_id = db.Column(db.String, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)