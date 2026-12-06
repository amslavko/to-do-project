"""Группы, роли групп и участники групп.

Сделано по образцу app/routes/projects.py. Каждый роут устроен одинаково:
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
from app.models import Group, GroupRole, GroupMember, GroupInvite, ProjectMember, Task
from app.permissions import (
    GROUP_PERMISSIONS, create_default_group_roles,
    require_project_member, require_project_permission,
    require_group_access, require_group_permission,
    effective_group_permissions, role_permissions, ensure_can_grant, ordered,
)

groups_bp = Blueprint('groups', __name__)


# ---------- схемы запросов ----------
class GroupCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    project_id = fields.UUID(required=True)
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))


class GroupUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))


class RoleSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    permissions = fields.List(
        fields.Str(validate=validate.OneOf(GROUP_PERMISSIONS)),
        load_default=list,
    )


class MemberRoleSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    role_id = fields.UUID(required=True)


class AddMemberSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    user_id = fields.UUID(required=True)
    role_id = fields.UUID(load_default=None)   # не указан -> роль «Member»


# ---------- сериализаторы (превращают объект БД в словарь для JSON) ----------
def _iso(dt):
    return dt.isoformat() if dt else None


def _group_dict(group):
    return {
        "id": str(group.id),
        "project_id": str(group.project_id),
        "created_by": str(group.created_by),
        "name": group.name,
        "created_at": _iso(group.created_at),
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
        "role_permissions": list(member.role.permissions or []),
        "is_project_owner": member.user_id == member.group.project.owner_id,
        "joined_at": _iso(member.joined_at),
    }


# ---------- вспомогательные функции ----------
def _get_role_or_404(group, role_id):
    role = GroupRole.query.filter_by(id=role_id, group_id=group.id).first()
    if role is None:
        raise ApiError("Role not found", 404)
    return role


def _get_member_or_404(group, user_id):
    member = GroupMember.query.filter_by(group_id=group.id, user_id=user_id).first()
    if member is None:
        raise ApiError("Member not found", 404)
    return member


def _group_name_taken(project_id, name, exclude_id=None):
    """Имя группы уникально в проекте (без учёта регистра)."""
    query = Group.query.filter(
        Group.project_id == project_id,
        func.lower(Group.name) == name.lower(),
    )
    if exclude_id is not None:
        query = query.filter(Group.id != exclude_id)
    return query.first() is not None


def _role_name_taken(group_id, name, exclude_id=None):
    """Имя роли уникально в группе (без учёта регистра)."""
    query = GroupRole.query.filter(
        GroupRole.group_id == group_id,
        func.lower(GroupRole.name) == name.lower(),
    )
    if exclude_id is not None:
        query = query.filter(GroupRole.id != exclude_id)
    return query.first() is not None


# ============================== группы ==============================

# 1. Список групп проекта
@groups_bp.route('/project/<uuid:project_id>', methods=['GET'])
@jwt_required()
def list_groups(project_id):
    """Все группы проекта. Смотреть может любой участник проекта.
    В каждой группе — мои права в ней (права проекта + роль в группе) и моя роль в группе."""
    user, project, me = require_project_member(project_id)
    project_perms = role_permissions(me.role)
    mine = {
        gm.group_id: gm for gm in GroupMember.query
        .join(Group, Group.id == GroupMember.group_id)
        .filter(Group.project_id == project.id, GroupMember.user_id == user.id)
    }
    groups = sorted(project.groups, key=lambda g: g.created_at)
    result = []
    for g in groups:
        gm = mine.get(g.id)
        perms = project_perms | (role_permissions(gm.role) if gm else set())
        result.append({
            **_group_dict(g),
            "members_count": len(g.members),
            "my_role": gm.role.name if gm else None,
            "my_permissions": sorted(perms),
        })
    return jsonify(result)


# 2. Создание группы
@groups_bp.route('/', methods=['POST'])
@jwt_required()
def create_group():
    """Создаёт группу, роли Admin/Member и делает автора Admin-ом группы."""
    data = load_json(GroupCreateSchema())
    user, project, _ = require_project_permission(data['project_id'], "group.create")
    name = clean_name(data['name'])
    if _group_name_taken(project.id, name):
        raise ApiError("Group with this name already exists", 409)

    group = Group(project=project, created_by=user.id, name=name)
    db.session.add(group)
    roles = create_default_group_roles(group)                       # роли Admin и Member
    db.session.add(GroupMember(group=group, user=user, role=roles["Admin"]))  # автор = Admin группы
    try:
        db.session.commit()
    except IntegrityError:          # два одинаковых запроса одновременно
        db.session.rollback()
        raise ApiError("Group with this name already exists", 409)
    return jsonify(_group_dict(group)), 201


# 3. Просмотр группы
@groups_bp.route('/<uuid:group_id>', methods=['GET'])
@jwt_required()
def get_group(group_id):
    """Группа + участники + мои права в ней."""
    user, group, project_member = require_group_access(group_id)
    perms = effective_group_permissions(group, user, project_member)
    members = sorted(group.members, key=lambda m: m.joined_at)
    return jsonify({
        **_group_dict(group),
        "members": [_member_dict(m) for m in members],
        "my_permissions": sorted(perms),
    })


# 4. Переименование группы
@groups_bp.route('/<uuid:group_id>', methods=['PATCH'])
@jwt_required()
def update_group(group_id):
    """Переименовать группу."""
    _, group, _ = require_group_permission(group_id, "group.edit")
    data = load_json(GroupUpdateSchema())
    name = clean_name(data['name'])
    if _group_name_taken(group.project_id, name, exclude_id=group.id):
        raise ApiError("Group with this name already exists", 409)
    group.name = name
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("Group with this name already exists", 409)
    return jsonify(_group_dict(group))


# 5. Удаление группы
@groups_bp.route('/<uuid:group_id>', methods=['DELETE'])
@jwt_required()
def delete_group(group_id):
    """Удалить группу ВМЕСТЕ с её задачами (и их комментариями/исполнителями).
    Фронтенд перед этим переспрашивает пользователя."""
    _, group, _ = require_group_permission(group_id, "group.delete")
    tasks = Task.query.filter_by(group_id=group.id).all()
    for task in tasks:
        db.session.delete(task)          # ORM-каскад удалит комментарии и назначения
    db.session.flush()
    db.session.delete(group)
    db.session.commit()
    return jsonify({"deleted": True, "deleted_tasks": len(tasks)})


# ============================== роли группы ==============================

# 6. Список ролей группы
@groups_bp.route('/<uuid:group_id>/roles', methods=['GET'])
@jwt_required()
def list_roles(group_id):
    _, group, _ = require_group_access(group_id)
    roles = sorted(group.roles, key=lambda r: r.created_at)
    return jsonify([_role_dict(r) for r in roles])


# 7. Создание роли группы
@groups_bp.route('/<uuid:group_id>/roles', methods=['POST'])
@jwt_required()
def create_role(group_id):
    _, group, perms = require_group_permission(group_id, "role.manage")
    data = load_json(RoleSchema())

    name = clean_name(data['name'])
    new_perms = ordered(data['permissions'], GROUP_PERMISSIONS)
    ensure_can_grant(perms, new_perms)
    if _role_name_taken(group.id, name):
        raise ApiError("Role with this name already exists", 409)

    role = GroupRole(group=group, name=name, permissions=new_perms)
    db.session.add(role)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("Role with this name already exists", 409)
    return jsonify(_role_dict(role)), 201


# 8. Изменение роли группы
@groups_bp.route('/<uuid:group_id>/roles/<uuid:role_id>', methods=['PATCH'])
@jwt_required()
def update_role(group_id, role_id):
    _, group, perms = require_group_permission(group_id, "role.manage")
    role = _get_role_or_404(group, role_id)
    data = load_json(RoleSchema(), partial=True)

    if 'name' in data:
        name = clean_name(data['name'])
        if _role_name_taken(group.id, name, exclude_id=role.id):
            raise ApiError("Role with this name already exists", 409)
        role.name = name
    if 'permissions' in data:
        new_perms = ordered(data['permissions'], GROUP_PERMISSIONS)
        ensure_can_grant(perms, new_perms)
        role.permissions = new_perms

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("Role with this name already exists", 409)
    return jsonify(_role_dict(role))


# 9. Удаление роли группы
@groups_bp.route('/<uuid:group_id>/roles/<uuid:role_id>', methods=['DELETE'])
@jwt_required()
def delete_role(group_id, role_id):
    _, group, _ = require_group_permission(group_id, "role.manage")
    role = _get_role_or_404(group, role_id)
    if role.members:
        raise ApiError("Role is assigned to members — reassign them first", 409)

    # приглашения с этой ролью остаются рабочими, просто без предустановленной роли
    GroupInvite.query.filter_by(role_id=role.id).update({"role_id": None})
    db.session.delete(role)
    db.session.commit()
    return jsonify({"deleted": True})


# ============================== участники группы ==============================

# 10a. Добавить участника проекта в группу (без ссылки-приглашения)
@groups_bp.route('/<uuid:group_id>/members', methods=['POST'])
@jwt_required()
def add_member(group_id):
    """Добавить в группу человека, который уже состоит в проекте. Нужно member.manage в группе."""
    _, group, perms = require_group_permission(group_id, "member.manage")
    data = load_json(AddMemberSchema())

    if ProjectMember.query.filter_by(project_id=group.project_id, user_id=data['user_id']).first() is None:
        raise ApiError("User must be a project member", 400)
    if GroupMember.query.filter_by(group_id=group.id, user_id=data['user_id']).first():
        raise ApiError("User is already a member of this group", 409)

    if data['role_id'] is None:
        role = GroupRole.query.filter(
            GroupRole.group_id == group.id, func.lower(GroupRole.name) == "member").first()
        if role is None:
            raise ApiError("There is no 'Member' role here — pass role_id explicitly", 400)
    else:
        role = _get_role_or_404(group, data['role_id'])
    ensure_can_grant(perms, role_permissions(role))

    member = GroupMember(group=group, user_id=data['user_id'], role=role)
    db.session.add(member)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("User is already a member of this group", 409)
    return jsonify(_member_dict(member)), 201


# 10. Смена роли участника группы
@groups_bp.route('/<uuid:group_id>/members/<uuid:user_id>', methods=['PATCH'])
@jwt_required()
def change_member_role(group_id, user_id):
    """Сменить роль участника группы."""
    user, group, perms = require_group_permission(group_id, "member.manage")
    data = load_json(MemberRoleSchema())
    target = _get_member_or_404(group, user_id)

    if target.user_id == group.project.owner_id:
        raise ApiError("The project creator's role can't be changed", 403)
    if target.user_id == user.id:
        raise ApiError("You can't change your own role", 403)
    ensure_can_grant(perms, role_permissions(target.role),
                     "You can't modify a member with higher permissions")

    new_role = _get_role_or_404(group, data['role_id'])
    ensure_can_grant(perms, role_permissions(new_role))

    target.role = new_role
    db.session.commit()
    return jsonify(_member_dict(target))


# 11. Исключение участника / выход из группы
@groups_bp.route('/<uuid:group_id>/members/<uuid:user_id>', methods=['DELETE'])
@jwt_required()
def remove_member(group_id, user_id):
    """Исключить участника. Выйти из группы самому можно всегда."""
    user, group, project_member = require_group_access(group_id)
    target = _get_member_or_404(group, user_id)

    if target.user_id != user.id:                       # исключаем другого человека
        if target.user_id == group.project.owner_id:
            raise ApiError("The project creator can't be removed", 403)
        perms = effective_group_permissions(group, user, project_member)
        if "member.manage" not in perms:
            raise ApiError("Forbidden: 'member.manage' permission required", 403)
        ensure_can_grant(perms, role_permissions(target.role),
                         "You can't remove a member with higher permissions")

    db.session.delete(target)
    db.session.commit()
    return jsonify({"deleted": True})
