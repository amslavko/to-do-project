"""Рекомендации задач и мой профиль навыков (шаг 12, ML-3; см. docs/step12-api-changes.md),
прогноз времени и риск опоздать (шаг 13, ML-4; см. docs/step13-api-changes.md),
подсказки тегов по тексту задачи (шаг 15, ML-6; см. docs/step15-api-changes.md).

Приватность (решение команды, раздел 6 плана): человек видит ТОЛЬКО свои рекомендации, свою
статистику и свои прогнозы. Эндпоинтов, которые показывают навыки или прогнозы других людей
или рейтинг команды, нет и не будет. Риск опоздать считается по МОЕЙ скорости и только для МОИХ задач.
"""
import math
import random
from datetime import datetime, timezone

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from marshmallow import Schema, fields, validate
from sqlalchemy.orm import selectinload

from app.api_utils import int_arg, load_json
from app.ml import tagging
from app.ml import model as time_model
from app.ml.impressions import log_shown
from app.ml.recommend import recommend
from app.ml.skills import project_profiles, project_signature
from app.models import Tag, Task, TaskAssignee, TaskTag
from app.permissions import require_project_member, require_task_access
from app.routes.tasks import _as_utc, _comment_counts, _task_dict, normalize_tag, visible_tasks_query

recommendations_bp = Blueprint('recommendations', __name__)

RISK_HIGH = 0.5        # значок «риск опоздать»
RISK_MEDIUM = 0.25     # «стоит поторопиться» (только в карточке задачи)


# ============================== прогноз времени (шаг 13) ==============================

def _time_predictor(project_id):
    return time_model.predictor(project_id, project_signature(project_id))


def _my_active_task_ids(project_id, user_id):
    """Задачи проекта «в работе», где я исполнитель, — моя загрузка."""
    rows = (Task.query.with_entities(Task.id)
            .filter(Task.project_id == project_id, Task.status == "in_progress",
                    Task.assignees.any(TaskAssignee.user_id == user_id))
            .all())
    return {row[0] for row in rows}


def _elapsed_hours(task, user_id, now):
    """Сколько я уже работаю над задачей (те же правила, что в app/ml/features.py):
    от первого перехода в «В работе», иначе — от моего назначения. Не в работе — 0."""
    if task.status != "in_progress":
        return 0.0
    started = next((e.created_at for e in task.status_events if e.to_status == "in_progress"), None)
    if started is None:
        mine = next((a for a in task.assignees if a.user_id == user_id), None)
        started = mine.assigned_at if mine and mine.assigned_at else task.created_at
    return max(0.0, (now - _as_utc(started)).total_seconds() / 3600)


def _hours(log_hours):
    return round(math.exp(log_hours), 1)


def _risk(predictor, mu, task, user_id, now):
    """Риск не успеть к сроку для меня, или None (нет срока / задача сделана)."""
    if task.due_at is None or task.status == "done":
        return None
    left = (_as_utc(task.due_at) - now).total_seconds() / 3600
    elapsed = _elapsed_hours(task, user_id, now)
    probability = predictor.late_probability(mu, elapsed, left)
    if left <= 0:
        level = "overdue"
    elif probability >= RISK_HIGH:
        level = "high"
    elif probability >= RISK_MEDIUM:
        level = "medium"
    else:
        level = "low"
    return {"probability": round(probability, 2), "level": level,
            "left_hours": round(left, 1), "elapsed_hours": round(elapsed, 1)}


def _tag_names(task):
    return [link.tag.name for link in task.tag_links]


@recommendations_bp.route('/tasks/<uuid:task_id>/estimate', methods=['GET'])
@jwt_required()
def task_estimate(task_id):
    """Сколько эта задача займёт У МЕНЯ (если я исполнитель — мой прогноз, иначе — «если возьму сейчас»).
    Ответ: {predicted_hours, low_hours, high_hours (80%-интервал), source: model|profile,
    assigned_to_me, risk: {probability, level, left_hours, elapsed_hours} | null}."""
    user, task, _ = require_task_access(task_id)
    now = datetime.now(timezone.utc)
    predictor = _time_predictor(task.project_id)
    workload = len(_my_active_task_ids(task.project_id, user.id) - {task.id})
    mu = float(predictor.predict_log([(str(user.id), _tag_names(task), task.priority, workload)])[0])
    low, high = predictor.interval(mu)
    return jsonify({
        "predicted_hours": _hours(mu),
        "low_hours": round(low, 1),
        "high_hours": round(high, 1),
        "source": predictor.source,
        "assigned_to_me": any(a.user_id == user.id for a in task.assignees),
        "risk": _risk(predictor, mu, task, user.id, now),
    })


@recommendations_bp.route('/projects/<uuid:project_id>/risks', methods=['GET'])
@jwt_required()
def my_risks(project_id):
    """Риск опоздать по МОИМ незавершённым задачам со сроком.
    Ответ: {items: [{task_id, predicted_hours, probability, level, left_hours, elapsed_hours}], source}.
    level: low | medium | high | overdue (срок уже прошёл)."""
    user, project, _ = require_project_member(project_id)
    now = datetime.now(timezone.utc)
    tasks = (Task.query
             .filter(Task.project_id == project.id, Task.status != "done", Task.due_at.isnot(None),
                     Task.assignees.any(TaskAssignee.user_id == user.id))
             .options(selectinload(Task.status_events), selectinload(Task.assignees),
                      selectinload(Task.tag_links).joinedload(TaskTag.tag))
             .all())
    predictor = _time_predictor(project.id)
    active = _my_active_task_ids(project.id, user.id)
    rows = [(str(user.id), _tag_names(t), t.priority, len(active - {t.id})) for t in tasks]
    items = []
    for task, mu in zip(tasks, predictor.predict_log(rows)):
        risk = _risk(predictor, float(mu), task, user.id, now)
        items.append({"task_id": str(task.id), "predicted_hours": _hours(mu), **risk})
    items.sort(key=lambda item: -item["probability"])
    return jsonify({"items": items, "source": predictor.source})


@recommendations_bp.route('/projects/<uuid:project_id>/recommendations', methods=['GET'])
@jwt_required()
def list_recommendations(project_id):
    """Свободные задачи, которые подходят мне больше всего. ?limit=5 (1–20).
    Ответ: {items: [{task, score, reason, predicted_hours}], has_profile}.
    Шаг 14: последнее место может быть «прокачай навык» (reason.kind = explore); показ пишется в журнал."""
    user, project, me = require_project_member(project_id)
    limit = int_arg("limit", 5, 1, 20)

    query, project_perms, group_perms = visible_tasks_query(project, user, me)
    tasks = (
        query.filter(Task.status == "todo", ~Task.assignees.any())
        .options(selectinload(Task.tag_links).joinedload(TaskTag.tag),
                 selectinload(Task.assignees).joinedload(TaskAssignee.user))
        .all()
    )
    profiles, _ = project_profiles(project.id)
    profile = profiles.get(str(user.id), {})
    candidates = [(task, _tag_names(task)) for task in tasks]
    now = datetime.now(timezone.utc)
    rng = random.Random(f"{user.id}:{project.id}:{now.date()}")     # один и тот же выбор весь день
    best = recommend(candidates, profile, now, limit, rng=rng)
    log_shown(project.id, user.id, best, now)

    # шаг 13: сколько каждая задача займёт у меня (порядок по-прежнему по профилю — см. step13-api-changes.md)
    workload = len(_my_active_task_ids(project.id, user.id))
    predicted = _time_predictor(project.id).predict_log(
        [(str(user.id), _tag_names(task), task.priority, workload) for task, _, _ in best])

    counts = _comment_counts([task.id for task, _, _ in best])
    return jsonify({
        "items": [
            {"task": {**_task_dict(task, counts.get(task.id, 0)),
                      "my_permissions": sorted(group_perms.get(task.group_id, project_perms))},
             "score": round(score, 3),
             "reason": reason,
             "predicted_hours": _hours(mu)}
            for (task, score, reason), mu in zip(best, predicted)
        ],
        "has_profile": bool(profile),
    })


@recommendations_bp.route('/projects/<uuid:project_id>/me/skills', methods=['GET'])
@jwt_required()
def my_skills(project_id):
    """Мой профиль навыков в проекте — только мой.
    Ответ: {tasks_done, tags: [{tag, tasks, speed, median_hours, team_median_hours, reopen_rate}]}.
    speed < 1 — я делаю такие задачи быстрее команды (0.6 = на 40% быстрее)."""
    user, project, _ = require_project_member(project_id)
    profiles, _ = project_profiles(project.id)
    profile = profiles.get(str(user.id), {})
    done = (Task.query.filter(Task.project_id == project.id, Task.status == "done",
                              Task.assignees.any(TaskAssignee.user_id == user.id)).count())
    tags = [{"tag": tag, **{k: v for k, v in cell.items() if k != "skill"}}
            for tag, cell in profile.items()]
    tags.sort(key=lambda item: (-item["tasks"], item["tag"]))
    return jsonify({"tasks_done": done, "tags": tags})


# ============================== подсказки тегов (шаг 15) ==============================

class SuggestTagsSchema(Schema):
    title = fields.String(load_default="", validate=validate.Length(max=255))
    description = fields.String(load_default="", allow_none=True, validate=validate.Length(max=2000))
    tags = fields.List(fields.String(validate=validate.Length(max=60)), load_default=list,
                       validate=validate.Length(max=20))


@recommendations_bp.route('/projects/<uuid:project_id>/tags/suggest', methods=['POST'])
@jwt_required()
def suggest_tags(project_id):
    """Подсказать теги для задачи по её тексту (форма создания/редактирования).
    Тело: {title, description, tags: [уже выбранные]}. Ответ: {suggestions: [{tag, confidence}], source}.
    source: model (у проекта есть модель) | keywords (пока задач с тегами мало — словарь)."""
    _, project, _ = require_project_member(project_id)
    data = load_json(SuggestTagsSchema())
    title, description = data["title"].strip(), (data["description"] or "").strip()
    if not title and not description:
        return jsonify({"suggestions": [], "source": "keywords"})
    chosen = {name for name in map(normalize_tag, data["tags"]) if name}
    project_tags = [name for (name,) in Tag.query.with_entities(Tag.name).filter_by(project_id=project.id)]
    found, source = tagging.suggest(project.id, title, description, chosen, project_tags)
    return jsonify({"suggestions": [{"tag": tag, "confidence": round(value, 2)} for tag, value in found],
                    "source": source})
