"""Задачи и исполнители задач.

ЭТО ЭТАЛОН для Типа 2: комментарии (app/routes/comments.py) делаются по тому же шаблону.
Роут устроен как в projects.py:
  1. @jwt_required()                  — без токена не пустит
  2. require_*()                      — проверка доступа/прав (бросает ApiError 404/403)
  3. load_json(Schema)                — валидация тела запроса (бросает ApiError 400)
  4. работа с БД + commit
  5. return jsonify(...) через сериализатор (_xxx_dict)

Права на задачу = права роли в проекте + права роли в группе задачи
(см. effective_task_permissions в permissions.py). Задача без группы — только права проекта.
Видимость (шаг 9): задачу видит тот, у кого есть task.view_all для неё, её исполнитель или автор.
Невидимую задачу API не отдаёт (404), из списка она отфильтровывается.
Шаг 10: у задач есть хештеги (tags) и история статусов (GET /api/tasks/{id}/history) —
это данные для будущих рекомендаций (docs/ml-recommendations-plan.md).
"""
import re
import uuid
from datetime import timezone

from dateutil.parser import isoparse
from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from marshmallow import Schema, fields, validate, EXCLUDE
from sqlalchemy import case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app import db
from app.api_utils import ApiError, load_json, int_arg
from app.ml.impressions import mark_taken
from app.ml.tagging import forget as forget_tagging
from app.models import (
    Group, GroupMember, ProjectMember, Task, TaskAssignee, Comment, Tag, TaskTag, TaskStatusEvent,
)
from app.models.base import utcnow
from app.permissions import (
    require_project_member, require_project_permission, effective_group_permissions, effective_task_permissions,
    require_task_access, require_task_permission, role_permissions,
)

tasks_bp = Blueprint('tasks', __name__)

STATUSES = ["todo", "in_progress", "done"]
PRIORITIES = ["low", "medium", "high", "critical"]
PRIORITY_RANK = {"low": 1, "medium": 2, "high": 3, "critical": 4}
SORT_FIELDS = ["created_at", "due_at", "priority"]
MAX_TAGS_PER_TASK = 10
TAG_MAX_LENGTH = 30
# тег начинается с буквы/цифры, дальше буквы, цифры и . + # - _  (c#, node.js, ci-cd, c++)
TAG_PATTERN = re.compile(r"[^\W_][\w.+#-]*")


# ============================== схемы запросов ==============================

class TaskCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    title = fields.Str(required=True, validate=validate.Length(min=1, max=255))
    description = fields.Str(allow_none=True, load_default=None, validate=validate.Length(max=2000))
    group_id = fields.UUID(allow_none=True, load_default=None)
    priority = fields.Str(validate=validate.OneOf(PRIORITIES), load_default="medium")
    due_at = fields.DateTime(allow_none=True, load_default=None)
    assignee_ids = fields.List(fields.UUID(), load_default=list)
    tags = fields.List(fields.Str(), load_default=list)


class TaskUpdateSchema(Schema):
    """Все поля необязательные (PATCH). Приходит только то, что нужно изменить."""
    class Meta:
        unknown = EXCLUDE

    title = fields.Str(validate=validate.Length(min=1, max=255))
    description = fields.Str(allow_none=True, validate=validate.Length(max=2000))
    group_id = fields.UUID(allow_none=True)
    priority = fields.Str(validate=validate.OneOf(PRIORITIES))
    status = fields.Str(validate=validate.OneOf(STATUSES))
    due_at = fields.DateTime(allow_none=True)
    tags = fields.List(fields.Str())          # весь новый список тегов (заменяет старый)


class StatusSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    status = fields.Str(required=True, validate=validate.OneOf(STATUSES))


class AssigneeSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    user_id = fields.UUID(required=True)


# ============================== сериализаторы ==============================

def _iso(dt):
    return dt.isoformat() if dt else None


def _task_dict(task, comments_count=0):
    assignees = sorted(task.assignees, key=lambda a: a.assigned_at)
    return {
        "id": str(task.id),
        "project_id": str(task.project_id),
        "group_id": str(task.group_id) if task.group_id else None,
        "created_by": str(task.created_by),
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "due_at": _iso(task.due_at),
        "created_at": _iso(task.created_at),
        "completed_at": _iso(task.completed_at),
        "comments_count": comments_count,
        "tags": sorted(link.tag.name for link in task.tag_links),
        "assignees": [
            {"user_id": str(a.user_id), "username": a.user.username}
            for a in assignees
        ],
    }


def _assignee_dict(assignee):
    return {
        "id": str(assignee.id),
        "task_id": str(assignee.task_id),
        "user_id": str(assignee.user_id),
        "username": assignee.user.username,
        "assigned_at": _iso(assignee.assigned_at),
    }


def _event_dict(event):
    return {
        "from_status": event.from_status,
        "to_status": event.to_status,
        "user_id": str(event.user_id) if event.user_id else None,
        "username": event.user.username if event.user else None,
        "created_at": _iso(event.created_at),
    }


# ============================== вспомогательное ==============================

def _comment_counts(task_ids):
    """{task_id: сколько комментариев} одним запросом — чтобы список не делал по запросу на задачу."""
    if not task_ids:
        return {}
    rows = (
        db.session.query(Comment.task_id, func.count(Comment.id))
        .filter(Comment.task_id.in_(task_ids))
        .group_by(Comment.task_id)
        .all()
    )
    return {task_id: count for task_id, count in rows}


def _task_response(task, perms=None):
    data = _task_dict(task, _comment_counts([task.id]).get(task.id, 0))
    if perms is not None:
        data["my_permissions"] = sorted(perms)
    return data


def _my_group_permissions(project, user, project_perms):
    """{group_id: права проекта + права роли в группе} для групп проекта, где я состою."""
    rows = (
        GroupMember.query.join(Group, Group.id == GroupMember.group_id)
        .filter(Group.project_id == project.id, GroupMember.user_id == user.id)
        .all()
    )
    return {gm.group_id: project_perms | role_permissions(gm.role) for gm in rows}


def visible_tasks_query(project, user, me):
    """Задачи проекта, которые человек видит (правило шага 9).
    Возвращает (query, права в проекте, {group_id: права в группе})."""
    project_perms = role_permissions(me.role)
    group_perms = _my_group_permissions(project, user, project_perms)
    query = Task.query.filter(Task.project_id == project.id)
    # без task.view_all в проекте — только задачи групп, где у меня есть task.view_all,
    # плюс те, где я исполнитель или автор
    if "task.view_all" not in project_perms:
        visible = [Task.created_by == user.id,
                   Task.assignees.any(TaskAssignee.user_id == user.id)]
        view_groups = [gid for gid, perms in group_perms.items() if "task.view_all" in perms]
        if view_groups:
            visible.append(Task.group_id.in_(view_groups))
        query = query.filter(or_(*visible))
    return query, project_perms, group_perms


def _as_utc(dt):
    """Время без часового пояса считаем UTC (чтобы не было сравнения naive и aware)."""
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _clean_title(value):
    value = (value or "").strip()
    if not value:
        raise ApiError("Title must not be empty", 400)
    return value


def _get_group_in_project(project, group_id):
    """Группа должна существовать и принадлежать ЭТОМУ проекту, иначе 404."""
    if group_id is None:
        return None
    group = db.session.get(Group, group_id)
    if group is None or group.project_id != project.id:
        raise ApiError("Group not found", 404)
    return group


def _permissions_in(group, user, project_member):
    """Права человека там, где лежит задача: в группе (проект + группа) или только в проекте."""
    if group is None:
        return role_permissions(project_member.role)
    return effective_group_permissions(group, user, project_member)


def _check_assignees(project, user_ids):
    """Все исполнители должны быть участниками проекта. Возвращает список без дублей."""
    unique = list(dict.fromkeys(user_ids))
    if not unique:
        return []
    found = {
        m.user_id for m in ProjectMember.query.filter(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id.in_(unique),
        )
    }
    missing = [str(u) for u in unique if u not in found]
    if missing:
        raise ApiError("Assignee must be a project member", 400, missing=missing)
    return unique


def _set_status(task, status, user):
    """Меняет статус и ведёт completed_at: при done ставим время, при выходе из done — сбрасываем.
    Каждая настоящая смена статуса пишется в историю (task_status_events)."""
    if status == task.status:
        return
    now = utcnow()
    task.completed_at = now if status == "done" else None
    db.session.add(TaskStatusEvent(task=task, user_id=user.id, from_status=task.status,
                                   to_status=status, created_at=now))
    task.status = status


# ---------- хештеги ----------

def normalize_tag(value):
    """'  #Docker ' -> 'docker', 'CI CD' -> 'ci-cd'. Пустой или кривой тег -> None."""
    name = re.sub(r"\s+", "-", (value or "").strip().lstrip("#").strip()).lower()
    if not name or len(name) > TAG_MAX_LENGTH or not TAG_PATTERN.fullmatch(name):
        return None
    return name


def _clean_tags(values):
    """Список тегов из запроса -> нормализованный список без дублей (порядок сохраняется)."""
    names, bad = [], []
    for value in values:
        name = normalize_tag(value)
        if name is None:
            bad.append(value)
        elif name not in names:
            names.append(name)
    if bad:
        raise ApiError(f"Invalid tag: up to {TAG_MAX_LENGTH} characters, letters, digits and . + # - _",
                       400, invalid=bad)
    if len(names) > MAX_TAGS_PER_TASK:
        raise ApiError(f"Too many tags: at most {MAX_TAGS_PER_TASK} per task", 400)
    return names


def _set_tags(task, project, names):
    """Ставит задаче ровно эти теги. Недостающие теги создаются в проекте,
    теги, которые больше нигде не используются, удаляются."""
    current = {link.tag.name: link for link in task.tag_links}
    removed = [link.tag for name, link in current.items() if name not in names]
    for name, link in current.items():
        if name not in names:
            task.tag_links.remove(link)          # delete-orphan удалит строку task_tags
    missing = [name for name in names if name not in current]
    if missing:
        existing = {t.name: t for t in Tag.query.filter(Tag.project_id == project.id, Tag.name.in_(missing))}
        for name in missing:
            tag = existing.get(name) or Tag(project_id=project.id, name=name)
            task.tag_links.append(TaskTag(tag=tag))
    db.session.flush()
    for tag in removed:
        if not TaskTag.query.filter_by(tag_id=tag.id).first():
            db.session.delete(tag)


# ---------- разбор параметров списка (?status=todo,done&q=...) ----------

def _arg_list(name, allowed):
    raw = request.args.get(name)
    if raw is None or raw == "":
        return None
    values = [v.strip() for v in raw.split(",") if v.strip()]
    bad = [v for v in values if v not in allowed]
    if bad:
        raise ApiError(f"Invalid '{name}' value: {', '.join(bad)}", 400)
    return values


def _arg_uuid(name, value):
    try:
        return uuid.UUID(value)
    except (ValueError, TypeError):
        raise ApiError(f"Invalid '{name}': must be a UUID", 400)


def _arg_date(name):
    raw = request.args.get(name)
    if not raw:
        return None
    try:
        return _as_utc(isoparse(raw))
    except ValueError:
        raise ApiError(f"Invalid '{name}': must be an ISO date", 400)


def _order_by(sort):
    """sort=created_at | due_at | priority; префикс '-' — по убыванию."""
    descending = sort.startswith("-")
    field = sort.lstrip("-")
    if field not in SORT_FIELDS:
        raise ApiError(f"Invalid 'sort': use one of {', '.join(SORT_FIELDS)} (prefix '-' for descending)", 400)
    if field == "priority":
        column = case(PRIORITY_RANK, value=Task.priority)
    else:
        column = getattr(Task, field)
    ordering = column.desc() if descending else column.asc()
    if field == "due_at":
        ordering = ordering.nulls_last()          # задачи без срока — всегда в конце
    return [ordering, Task.created_at.desc(), Task.id]   # хвост — чтобы страницы не «прыгали»


# ============================== задачи ==============================

@tasks_bp.route('/projects/<uuid:project_id>/tasks', methods=['GET'])
@jwt_required()
def list_tasks(project_id):
    """Список задач проекта с фильтрами, поиском, сортировкой и пагинацией.
    Смотреть может любой участник проекта. Ответ: {items, page, limit, total}."""
    user, project, me = require_project_member(project_id)
    query, project_perms, group_perms = visible_tasks_query(project, user, me)

    statuses = _arg_list("status", STATUSES)
    if statuses:
        query = query.filter(Task.status.in_(statuses))

    priorities = _arg_list("priority", PRIORITIES)
    if priorities:
        query = query.filter(Task.priority.in_(priorities))

    group_arg = request.args.get("group_id")
    if group_arg == "none":
        query = query.filter(Task.group_id.is_(None))
    elif group_arg:
        query = query.filter(Task.group_id == _arg_uuid("group_id", group_arg))

    tag_arg = request.args.get("tag")
    if tag_arg:
        tag_names = [normalize_tag(v) for v in tag_arg.split(",") if v.strip()]
        query = query.filter(Task.tag_links.any(
            TaskTag.tag.has(Tag.name.in_([n for n in tag_names if n]))))

    assignee_arg = request.args.get("assignee_id")
    if assignee_arg:
        assignee_id = user.id if assignee_arg == "me" else _arg_uuid("assignee_id", assignee_arg)
        query = query.filter(Task.assignees.any(TaskAssignee.user_id == assignee_id))

    text = (request.args.get("q") or "").strip()
    if text:
        escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        query = query.filter(or_(
            Task.title.ilike(pattern, escape="\\"),
            Task.description.ilike(pattern, escape="\\"),
        ))

    due_before = _arg_date("due_before")
    if due_before is not None:
        query = query.filter(Task.due_at <= due_before)
    due_after = _arg_date("due_after")
    if due_after is not None:
        query = query.filter(Task.due_at >= due_after)

    order = _order_by(request.args.get("sort") or "-created_at")
    page = int_arg("page", 1, 1, 1_000_000)
    limit = int_arg("limit", 20, 1, 100)

    total = query.order_by(None).count()
    tasks = (
        query.options(selectinload(Task.assignees).joinedload(TaskAssignee.user),
                      selectinload(Task.tag_links).joinedload(TaskTag.tag))
        .order_by(*order)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    counts = _comment_counts([t.id for t in tasks])
    return jsonify({
        "items": [
            {**_task_dict(t, counts.get(t.id, 0)),
             "my_permissions": sorted(group_perms.get(t.group_id, project_perms))}
            for t in tasks
        ],
        "page": page,
        "limit": limit,
        "total": total,
    })


@tasks_bp.route('/projects/<uuid:project_id>/tasks', methods=['POST'])
@jwt_required()
def create_task(project_id):
    """Создать задачу. Без group_id — задача всего проекта.
    Нужно право task.create там, где лежит задача (в группе или в проекте);
    если сразу указаны исполнители — ещё и task.assign."""
    user, project, me = require_project_member(project_id)
    data = load_json(TaskCreateSchema())

    group = _get_group_in_project(project, data['group_id'])
    perms = _permissions_in(group, user, me)
    if "task.create" not in perms:
        raise ApiError("Forbidden: 'task.create' permission required", 403)

    assignee_ids = _check_assignees(project, data['assignee_ids'])
    if assignee_ids and "task.assign" not in perms:
        raise ApiError("Forbidden: 'task.assign' permission required", 403)
    tag_names = _clean_tags(data['tags'])

    task = Task(
        project=project,
        group_id=group.id if group else None,
        created_by=user.id,
        title=_clean_title(data['title']),
        description=data['description'],
        priority=data['priority'],
        due_at=_as_utc(data['due_at']),
    )
    db.session.add(task)
    for uid in assignee_ids:
        db.session.add(TaskAssignee(task=task, user_id=uid))
    db.session.add(TaskStatusEvent(task=task, user_id=user.id, from_status=None,
                                   to_status=task.status or "todo", created_at=task.created_at or utcnow()))
    _set_tags(task, project, tag_names)
    db.session.commit()
    return jsonify(_task_response(task, effective_task_permissions(task, user, me))), 201


@tasks_bp.route('/tasks/<uuid:task_id>', methods=['GET'])
@jwt_required()
def get_task(task_id):
    """Задача с исполнителями + мои права на неё (по ним фронтенд прячет кнопки)."""
    user, task, member = require_task_access(task_id)
    perms = effective_task_permissions(task, user, member)
    return jsonify(_task_response(task, perms))


@tasks_bp.route('/tasks/<uuid:task_id>', methods=['PATCH'])
@jwt_required()
def update_task(task_id):
    """Частичное обновление (title, description, group_id, priority, due_at, status).
    Нужно task.edit. Исключение: если меняется ТОЛЬКО status — достаточно task.complete."""
    user, task, member = require_task_access(task_id)
    perms = effective_task_permissions(task, user, member)
    data = load_json(TaskUpdateSchema(), partial=True)

    only_status = set(data) == {"status"}
    allowed = "task.edit" in perms or (only_status and "task.complete" in perms)
    if not allowed:
        raise ApiError("Forbidden: 'task.edit' permission required", 403)

    if 'title' in data:
        task.title = _clean_title(data['title'])
    if 'description' in data:
        task.description = data['description']
    if 'priority' in data:
        task.priority = data['priority']
    if 'due_at' in data:
        task.due_at = _as_utc(data['due_at'])
    if 'status' in data:
        _set_status(task, data['status'], user)
    if 'tags' in data:
        _set_tags(task, task.project, _clean_tags(data['tags']))
    if 'group_id' in data:
        new_group = _get_group_in_project(task.project, data['group_id'])
        new_id = new_group.id if new_group else None
        if new_id != task.group_id:
            # переносить можно только туда, где у тебя тоже есть право править задачи
            if "task.edit" not in _permissions_in(new_group, user, member):
                raise ApiError("Forbidden: 'task.edit' permission required in the target group", 403)
            task.group_id = new_id

    db.session.commit()
    return jsonify(_task_response(task, effective_task_permissions(task, user, member)))


@tasks_bp.route('/tasks/<uuid:task_id>/status', methods=['PATCH'])
@jwt_required()
def change_status(task_id):
    """Drag & drop между колонками. При done сервер ставит completed_at, при выходе из done — null.
    Нужно task.edit или task.complete."""
    user, task, member = require_task_access(task_id)
    perms = effective_task_permissions(task, user, member)
    if not ({"task.edit", "task.complete"} & perms):
        raise ApiError("Forbidden: 'task.complete' permission required", 403)
    data = load_json(StatusSchema())

    _set_status(task, data['status'], user)
    db.session.commit()
    return jsonify({
        "id": str(task.id),
        "status": task.status,
        "completed_at": _iso(task.completed_at),
    })


@tasks_bp.route('/tasks/<uuid:task_id>', methods=['DELETE'])
@jwt_required()
def delete_task(task_id):
    """Удалить задачу вместе с её комментариями и назначениями."""
    _, task, _ = require_task_permission(task_id, "task.delete")
    db.session.delete(task)
    db.session.commit()
    return jsonify({"deleted": True})


@tasks_bp.route('/tasks/<uuid:task_id>/take', methods=['POST'])
@jwt_required()
def take_task(task_id):
    """«Беру задачу» (шаг 12, кнопка у рекомендаций): назначить себя и перевести в «В работе».
    Можно, если задачу видишь и можешь над ней работать (task.complete, task.edit или task.assign),
    задача не сделана и на ней ещё нет других исполнителей."""
    user, task, member = require_task_access(task_id)
    perms = effective_task_permissions(task, user, member)
    if not ({"task.complete", "task.edit", "task.assign"} & perms):
        raise ApiError("Forbidden: you can't work on this task", 403)
    if task.status == "done":
        raise ApiError("Task is already done", 409)
    mine = any(a.user_id == user.id for a in task.assignees)
    if task.assignees and not mine:
        raise ApiError("Task is already taken", 409)

    if not mine:
        task.assignees.append(TaskAssignee(user_id=user.id))
    _set_status(task, "in_progress", user)
    mark_taken(user.id, task.id)          # шаг 14: если задачу рекомендовали — рекомендацию приняли
    db.session.commit()
    return jsonify(_task_response(task, effective_task_permissions(task, user, member)))


@tasks_bp.route('/tasks/<uuid:task_id>/history', methods=['GET'])
@jwt_required()
def task_history(task_id):
    """История статусов задачи (от старых к новым). Видна тем, кому видна задача."""
    _, task, _ = require_task_access(task_id)
    return jsonify([_event_dict(e) for e in task.status_events])


# ============================== хештеги ==============================

@tasks_bp.route('/projects/<uuid:project_id>/tags', methods=['GET'])
@jwt_required()
def list_tags(project_id):
    """Используемые теги проекта для подсказок в форме задачи: [{id, name, tasks_count}],
    сначала самые используемые. Смотреть может любой участник проекта."""
    _, project, _ = require_project_member(project_id)
    rows = (
        db.session.query(Tag, func.count(TaskTag.task_id))
        .join(TaskTag, TaskTag.tag_id == Tag.id)          # только теги, которые где-то стоят
        .filter(Tag.project_id == project.id)
        .group_by(Tag.id)
        .order_by(func.count(TaskTag.task_id).desc(), Tag.name)
        .all()
    )
    return jsonify([{"id": str(tag.id), "name": tag.name, "tasks_count": count} for tag, count in rows])


@tasks_bp.route('/projects/<uuid:project_id>/tags/<uuid:tag_id>', methods=['DELETE'])
@jwt_required()
def delete_tag(project_id, tag_id):
    """Удаляет ненужный тег из проекта: он снимается со всех задач.
    Нужно право task.edit на уровне проекта — тег мог стоять на задачах любой группы."""
    _, project, _ = require_project_permission(project_id, "task.edit")
    tag = Tag.query.filter_by(id=tag_id, project_id=project.id).first()
    if tag is None:
        raise ApiError("Tag not found", 404)
    removed = TaskTag.query.filter_by(tag_id=tag.id).delete(synchronize_session="fetch")
    db.session.delete(tag)
    db.session.commit()
    forget_tagging(project.id)                   # модель подсказок обучалась и на этом теге
    return jsonify({"deleted": tag.name, "tasks_updated": removed})


# ============================== исполнители ==============================

@tasks_bp.route('/tasks/<uuid:task_id>/assignees', methods=['POST'])
@jwt_required()
def add_assignee(task_id):
    """Назначить исполнителя (он должен быть участником проекта)."""
    _, task, _ = require_task_permission(task_id, "task.assign")
    data = load_json(AssigneeSchema())
    user_id = data['user_id']

    _check_assignees(task.project, [user_id])
    if TaskAssignee.query.filter_by(task_id=task.id, user_id=user_id).first():
        raise ApiError("User is already assigned to this task", 409)

    assignee = TaskAssignee(task=task, user_id=user_id)
    db.session.add(assignee)
    try:
        db.session.commit()
    except IntegrityError:          # два одинаковых запроса одновременно
        db.session.rollback()
        raise ApiError("User is already assigned to this task", 409)
    return jsonify(_assignee_dict(assignee)), 201


@tasks_bp.route('/tasks/<uuid:task_id>/assignees/<uuid:user_id>', methods=['DELETE'])
@jwt_required()
def remove_assignee(task_id, user_id):
    """Снять исполнителя с задачи."""
    _, task, _ = require_task_permission(task_id, "task.assign")
    assignee = TaskAssignee.query.filter_by(task_id=task.id, user_id=user_id).first()
    if assignee is None:
        raise ApiError("Assignee not found", 404)
    db.session.delete(assignee)
    db.session.commit()
    return jsonify({"deleted": True})
