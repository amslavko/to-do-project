"""Система прав: список прав, роли по умолчанию и проверки доступа.

Как это работает (коротко):
  * У каждой роли есть список прав (строки вроде "task.create").
  * Роль проекта действует на ВЕСЬ проект, включая все его группы.
  * Роль группы действует только внутри этой группы.
  * Итоговые права человека в группе = права его роли в проекте + права его роли в группе.
  * Любой участник проекта может ПРОСМАТРИВАТЬ проект и группы (только чтение).
  * Задачи видны не всем (шаг 9). Человек видит задачу, если:
      - у него есть право "task.view_all" для этой задачи (в роли проекта — все задачи проекта,
        в роли группы — все задачи этой группы), или
      - он исполнитель задачи, или
      - он её создал.
    Чужую невидимую задачу API не выдаёт (404), как будто её нет.
  * Права на задачу = права в проекте + права в группе задачи (если задача в группе и человек в ней состоит).
  * Не участнику проекта мы отвечаем 404, а не 403 — чтобы не раскрывать, что проект существует.
"""
import uuid

from flask_jwt_extended import get_jwt_identity

from app import db
from app.api_utils import ApiError
from app.models import (
    User, Project, ProjectMember, ProjectRole,
    Group, GroupMember, GroupRole, Task,
)

CREATOR_ROLE_NAME = "Creator"

# Права на уровне проекта (действуют во всех группах проекта)
PROJECT_PERMISSIONS = [
    "project.edit", "project.delete",
    "role.manage", "member.manage", "invite.create",
    "group.create", "group.edit", "group.delete",
    "task.view_all", "task.create", "task.edit", "task.delete", "task.assign",
    "task.complete", "comment.write",
]

# Права на уровне группы (действуют только внутри своей группы)
GROUP_PERMISSIONS = [
    "role.manage", "member.manage", "invite.create",
    "task.view_all", "task.create", "task.edit", "task.delete", "task.assign",
    "task.complete", "comment.write",
]

# Участник ГРУППЫ по умолчанию может отмечать задачи и писать комментарии — но только в своей группе.
_GROUP_MEMBER_PERMISSIONS = ["task.complete", "comment.write"]

# (имя роли, права) — создаются автоматически вместе с проектом / группой.
# Команда потом может их переименовать/изменить/удалить (кроме Creator).
DEFAULT_PROJECT_ROLES = [
    (CREATOR_ROLE_NAME, PROJECT_PERMISSIONS),
    ("Admin", [p for p in PROJECT_PERMISSIONS if p != "project.delete"]),
    # Участник ПРОЕКТА по умолчанию только смотрит (прав нет). Права проекта действуют
    # во ВСЕХ группах, поэтому рабочие права человек получает ролью в своей группе.
    ("Member", []),
]
DEFAULT_GROUP_ROLES = [
    ("Admin", GROUP_PERMISSIONS),
    ("Member", _GROUP_MEMBER_PERMISSIONS),
]


# ---------- роли по умолчанию ----------

def create_default_project_roles(project):
    """Добавляет проекту роли Creator/Admin/Member. Возвращает {имя: роль}."""
    roles = {}
    for name, perms in DEFAULT_PROJECT_ROLES:
        role = ProjectRole(project=project, name=name, permissions=list(perms))
        db.session.add(role)
        roles[name] = role
    return roles


def create_default_group_roles(group):
    """Добавляет группе роли Admin/Member. Возвращает {имя: роль}."""
    roles = {}
    for name, perms in DEFAULT_GROUP_ROLES:
        role = GroupRole(group=group, name=name, permissions=list(perms))
        db.session.add(role)
        roles[name] = role
    return roles


# ---------- кто делает запрос ----------

def current_user():
    """Пользователь из JWT-токена. Вызывать только в роутах с @jwt_required()."""
    try:
        user_id = uuid.UUID(get_jwt_identity())
    except (TypeError, ValueError):
        raise ApiError("Invalid token", 401)
    user = db.session.get(User, user_id)
    if user is None:
        raise ApiError("User not found", 401)
    return user


# ---------- проверки на уровне проекта ----------

def role_permissions(role):
    return set(role.permissions or [])


def require_project_member(project_id):
    """Любой участник проекта. Возвращает (user, project, project_member)."""
    user = current_user()
    project = db.session.get(Project, project_id)
    member = None
    if project is not None:
        member = ProjectMember.query.filter_by(
            project_id=project_id, user_id=user.id).first()
    if project is None or member is None:
        raise ApiError("Project not found", 404)
    return user, project, member


def require_project_permission(project_id, permission):
    """Участник проекта с нужным правом. Возвращает (user, project, project_member)."""
    user, project, member = require_project_member(project_id)
    if permission not in role_permissions(member.role):
        raise ApiError(f"Forbidden: '{permission}' permission required", 403)
    return user, project, member


# ---------- проверки на уровне группы ----------

def require_group_access(group_id):
    """Любой участник ПРОЕКТА, которому принадлежит группа (просмотр).
    Возвращает (user, group, project_member)."""
    user = current_user()
    group = db.session.get(Group, group_id)
    member = None
    if group is not None:
        member = ProjectMember.query.filter_by(
            project_id=group.project_id, user_id=user.id).first()
    if group is None or member is None:
        raise ApiError("Group not found", 404)
    return user, group, member


def effective_group_permissions(group, user, project_member):
    """Права проекта + права роли в группе (если человек состоит в группе)."""
    perms = role_permissions(project_member.role)
    group_member = GroupMember.query.filter_by(
        group_id=group.id, user_id=user.id).first()
    if group_member is not None:
        perms |= role_permissions(group_member.role)
    return perms


def require_group_permission(group_id, permission):
    """Участник проекта, у которого в этой группе есть нужное право.
    Возвращает (user, group, effective_permissions)."""
    user, group, project_member = require_group_access(group_id)
    perms = effective_group_permissions(group, user, project_member)
    if permission not in perms:
        raise ApiError(f"Forbidden: '{permission}' permission required", 403)
    return user, group, perms


# ---------- проверки на уровне задачи ----------

def effective_task_permissions(task, user, project_member):
    """Все права человека применительно к задаче:
    права его роли в проекте + (если задача лежит в группе и он в ней состоит) права роли в группе.
    Для задачи без группы работают только права проекта."""
    perms = role_permissions(project_member.role)
    if task.group_id is not None:
        group_member = GroupMember.query.filter_by(
            group_id=task.group_id, user_id=user.id).first()
        if group_member is not None:
            perms |= role_permissions(group_member.role)
    return perms


def can_view_task(task, user, perms):
    """Видит ли человек задачу: право task.view_all, или он исполнитель, или автор."""
    if "task.view_all" in perms or task.created_by == user.id:
        return True
    return any(a.user_id == user.id for a in task.assignees)


def require_task_access(task_id):
    """Участник проекта, которому ВИДНА задача (см. can_view_task).
    Возвращает (user, task, project_member). Не участнику и тому, кому задача не видна, — 404."""
    user = current_user()
    task = db.session.get(Task, task_id)
    member = None
    if task is not None:
        member = ProjectMember.query.filter_by(
            project_id=task.project_id, user_id=user.id).first()
    if task is None or member is None:
        raise ApiError("Task not found", 404)
    if not can_view_task(task, user, effective_task_permissions(task, user, member)):
        raise ApiError("Task not found", 404)
    return user, task, member


def require_task_permission(task_id, permission):
    """Участник проекта, у которого для ЭТОЙ задачи есть нужное право.
    Возвращает (user, task, effective_permissions)."""
    user, task, member = require_task_access(task_id)
    perms = effective_task_permissions(task, user, member)
    if permission not in perms:
        raise ApiError(f"Forbidden: '{permission}' permission required", 403)
    return user, task, perms


# ---------- защита от повышения прав ----------

def ensure_can_grant(actor_permissions, requested_permissions,
                     message="You can't grant permissions you don't have"):
    """Нельзя выдать (или трогать) права, которых нет у тебя самого.
    Иначе человек с правом role.manage мог бы создать роль со всеми правами
    и назначить её себе."""
    missing = set(requested_permissions) - set(actor_permissions)
    if missing:
        raise ApiError(message, 403, missing=sorted(missing))


def ordered(requested, allowed):
    """Убирает дубли и приводит права к порядку из списка allowed."""
    wanted = set(requested)
    return [p for p in allowed if p in wanted]
