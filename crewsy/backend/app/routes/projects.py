"""Проекты, роли проекта и участники проекта.

ЭТО ЭТАЛОН для Типа 2: роуты групп (app/routes/groups.py) делаются по тому же шаблону.
Каждый роут устроен одинаково:
  1. @jwt_required()                      — без токена не пустит
  2. require_*()                          — проверка доступа/прав (бросает ApiError 404/403)
  3. load_json(Schema)                    — валидация тела запроса (бросает ApiError 400)
  4. работа с БД через модели + commit
  5. return jsonify(...) через функцию-сериализатор (_xxx_dict)
Ошибки нигде не возвращаем руками — просто raise ApiError(...).
"""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from marshmallow import Schema, fields, validate, EXCLUDE
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.api_utils import ApiError, load_json, clean_name
from app.ml import model as time_model
from app.ml import tagging
from app.models import (
    Project, ProjectRole, ProjectMember, ProjectInvite,
    Group, GroupMember, Task, TaskAssignee,
)
from app.permissions import (
    CREATOR_ROLE_NAME, PROJECT_PERMISSIONS, GROUP_PERMISSIONS,
    create_default_project_roles, current_user,
    require_project_member, require_project_permission,
    role_permissions, ensure_can_grant, ordered,
)

projects_bp = Blueprint('projects', __name__)


# ============================== схемы запросов ==============================

class ProjectSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.Str(required=True, validate=validate.Length(min=1, max=255))


class RoleSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    permissions = fields.List(
        fields.Str(validate=validate.OneOf(PROJECT_PERMISSIONS)),
        load_default=list,
    )


class MemberRoleSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    role_id = fields.UUID(required=True)


# ============================== сериализаторы ==============================

def _iso(dt):
    return dt.isoformat() if dt else None


def _project_dict(project):
    return {
        "id": str(project.id),
        "name": project.name,
        "owner_id": str(project.owner_id),
        "created_at": _iso(project.created_at),
    }


def _role_dict(role):
    return {
        "id": str(role.id),
        "name": role.name,
        "permissions": list(role.permissions or []),
        "created_at": _iso(role.created_at),
    }


def _member_dict(member):
    return {
        "id": str(member.id),
        "user_id": str(member.user_id),
        "username": member.user.username,
        "role_id": str(member.role_id),
        "role_name": member.role.name,
        "joined_at": _iso(member.joined_at),
    }


# ============================== вспомогательное ==============================

def _get_role_or_404(project, role_id):
    role = ProjectRole.query.filter_by(id=role_id, project_id=project.id).first()
    if role is None:
        raise ApiError("Role not found", 404)
    return role


def _get_member_or_404(project, user_id):
    member = ProjectMember.query.filter_by(
        project_id=project.id, user_id=user_id).first()
    if member is None:
        raise ApiError("Member not found", 404)
    return member


def _role_name_taken(project_id, name, exclude_id=None):
    """Имена ролей уникальны в проекте без учёта регистра (Admin == admin)."""
    query = ProjectRole.query.filter(
        ProjectRole.project_id == project_id,
        func.lower(ProjectRole.name) == name.lower(),
    )
    if exclude_id is not None:
        query = query.filter(ProjectRole.id != exclude_id)
    return query.first() is not None


# ============================== проекты ==============================

@projects_bp.route('/permissions', methods=['GET'])
@jwt_required()
def list_permissions():
    """Справочник прав — нужен фронтенду для редактора ролей."""
    current_user()
    return jsonify({"project": PROJECT_PERMISSIONS, "group": GROUP_PERMISSIONS})


@projects_bp.route('/', methods=['GET'])
@jwt_required()
def list_projects():
    """Проекты, в которых я состою."""
    user = current_user()
    projects = (
        Project.query
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .filter(ProjectMember.user_id == user.id)
        .order_by(Project.created_at.desc())
        .all()
    )
    return jsonify([_project_dict(p) for p in projects])


@projects_bp.route('/', methods=['POST'])
@jwt_required()
def create_project():
    """Создаёт проект, роли Creator/Admin/Member и делает автора Creator-ом."""
    user = current_user()
    data = load_json(ProjectSchema())

    project = Project(name=clean_name(data['name']), owner_id=user.id)
    db.session.add(project)
    roles = create_default_project_roles(project)
    db.session.add(ProjectMember(
        project=project, user=user, role=roles[CREATOR_ROLE_NAME]))
    db.session.commit()

    return jsonify(_project_dict(project)), 201


@projects_bp.route('/<uuid:project_id>', methods=['GET'])
@jwt_required()
def get_project(project_id):
    """Проект + участники + мои права в нём."""
    user, project, me = require_project_member(project_id)
    members = sorted(project.members, key=lambda m: m.joined_at)
    return jsonify({
        **_project_dict(project),
        "members": [_member_dict(m) for m in members],
        "my_role": me.role.name,
        "my_permissions": ordered(role_permissions(me.role), PROJECT_PERMISSIONS),
        "is_owner": project.owner_id == user.id,
    })


@projects_bp.route('/<uuid:project_id>', methods=['PATCH'])
@jwt_required()
def update_project(project_id):
    """Переименовать проект."""
    _, project, _ = require_project_permission(project_id, "project.edit")
    data = load_json(ProjectSchema())
    project.name = clean_name(data['name'])
    db.session.commit()
    return jsonify(_project_dict(project))


@projects_bp.route('/<uuid:project_id>', methods=['DELETE'])
@jwt_required()
def delete_project(project_id):
    """Удалить проект вместе со всем содержимым (группы, задачи, роли, участники)."""
    _, project, _ = require_project_permission(project_id, "project.delete")
    db.session.delete(project)
    db.session.commit()
    time_model.forget(project_id)          # шаг 13: модель времени проекта больше не нужна
    tagging.forget(project_id)             # шаг 15: модель тегов тоже
    return jsonify({"deleted": True})


# ============================== роли проекта ==============================

@projects_bp.route('/<uuid:project_id>/roles', methods=['GET'])
@jwt_required()
def list_roles(project_id):
    _, project, _ = require_project_member(project_id)
    roles = sorted(project.roles, key=lambda r: r.created_at)
    return jsonify([_role_dict(r) for r in roles])


@projects_bp.route('/<uuid:project_id>/roles', methods=['POST'])
@jwt_required()
def create_role(project_id):
    _, project, me = require_project_permission(project_id, "role.manage")
    data = load_json(RoleSchema())

    name = clean_name(data['name'])
    perms = ordered(data['permissions'], PROJECT_PERMISSIONS)
    ensure_can_grant(role_permissions(me.role), perms)
    if _role_name_taken(project.id, name):
        raise ApiError("Role with this name already exists", 409)

    role = ProjectRole(project=project, name=name, permissions=perms)
    db.session.add(role)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("Role with this name already exists", 409)
    return jsonify(_role_dict(role)), 201


@projects_bp.route('/<uuid:project_id>/roles/<uuid:role_id>', methods=['PATCH'])
@jwt_required()
def update_role(project_id, role_id):
    _, project, me = require_project_permission(project_id, "role.manage")
    role = _get_role_or_404(project, role_id)
    if role.name == CREATOR_ROLE_NAME:
        raise ApiError("The Creator role can't be changed", 403)
    data = load_json(RoleSchema(), partial=True)

    if 'name' in data:
        name = clean_name(data['name'])
        if _role_name_taken(project.id, name, exclude_id=role.id):
            raise ApiError("Role with this name already exists", 409)
        role.name = name
    if 'permissions' in data:
        perms = ordered(data['permissions'], PROJECT_PERMISSIONS)
        ensure_can_grant(role_permissions(me.role), perms)
        role.permissions = perms

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("Role with this name already exists", 409)
    return jsonify(_role_dict(role))


@projects_bp.route('/<uuid:project_id>/roles/<uuid:role_id>', methods=['DELETE'])
@jwt_required()
def delete_role(project_id, role_id):
    _, project, _ = require_project_permission(project_id, "role.manage")
    role = _get_role_or_404(project, role_id)
    if role.name == CREATOR_ROLE_NAME:
        raise ApiError("The Creator role can't be deleted", 403)
    if role.members:
        raise ApiError("Role is assigned to members — reassign them first", 409)

    # приглашения с этой ролью остаются рабочими, просто без предустановленной роли
    ProjectInvite.query.filter_by(role_id=role.id).update({"role_id": None})
    db.session.delete(role)
    db.session.commit()
    return jsonify({"deleted": True})


# ============================== участники проекта ==============================

@projects_bp.route('/<uuid:project_id>/members/<uuid:user_id>', methods=['PATCH'])
@jwt_required()
def change_member_role(project_id, user_id):
    """Сменить роль участника."""
    user, project, me = require_project_permission(project_id, "member.manage")
    data = load_json(MemberRoleSchema())
    target = _get_member_or_404(project, user_id)

    if target.user_id == project.owner_id:
        raise ApiError("The project creator's role can't be changed", 403)
    if target.user_id == user.id:
        raise ApiError("You can't change your own role", 403)

    actor_perms = role_permissions(me.role)
    ensure_can_grant(actor_perms, role_permissions(target.role),
                     "You can't modify a member with higher permissions")

    new_role = _get_role_or_404(project, data['role_id'])
    if new_role.name == CREATOR_ROLE_NAME:
        raise ApiError("The Creator role can't be assigned", 403)
    ensure_can_grant(actor_perms, role_permissions(new_role))

    target.role = new_role
    db.session.commit()
    return jsonify(_member_dict(target))


@projects_bp.route('/<uuid:project_id>/members/<uuid:user_id>', methods=['DELETE'])
@jwt_required()
def remove_member(project_id, user_id):
    """Исключить участника. Выйти из проекта самому можно всегда (кроме создателя)."""
    user, project, me = require_project_member(project_id)
    target = _get_member_or_404(project, user_id)

    if target.user_id == project.owner_id:
        raise ApiError("The project creator can't be removed", 403)

    if target.user_id != user.id:
        actor_perms = role_permissions(me.role)
        if "member.manage" not in actor_perms:
            raise ApiError("Forbidden: 'member.manage' permission required", 403)
        ensure_can_grant(actor_perms, role_permissions(target.role),
                         "You can't remove a member with higher permissions")

    # вместе с проектом человек теряет и группы, и назначения на задачи этого проекта
    GroupMember.query.filter(
        GroupMember.user_id == target.user_id,
        GroupMember.group_id.in_(
            db.session.query(Group.id).filter(Group.project_id == project.id)),
    ).delete(synchronize_session=False)
    TaskAssignee.query.filter(
        TaskAssignee.user_id == target.user_id,
        TaskAssignee.task_id.in_(
            db.session.query(Task.id).filter(Task.project_id == project.id)),
    ).delete(synchronize_session=False)

    db.session.delete(target)
    db.session.commit()
    return jsonify({"deleted": True})
