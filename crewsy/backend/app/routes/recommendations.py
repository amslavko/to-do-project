"""Рекомендации задач и мой профиль навыков (шаг 12, ML-3; см. docs/step12-api-changes.md).

Приватность (решение команды, раздел 6 плана): человек видит ТОЛЬКО свои рекомендации и свою
статистику. Эндпоинтов, которые показывают навыки других людей или рейтинг команды, нет и не будет.
"""
from datetime import datetime, timezone

from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from sqlalchemy.orm import selectinload

from app.api_utils import int_arg
from app.ml.recommend import recommend
from app.ml.skills import project_profiles
from app.models import Task, TaskAssignee, TaskTag
from app.permissions import require_project_member
from app.routes.tasks import _comment_counts, _task_dict, visible_tasks_query

recommendations_bp = Blueprint('recommendations', __name__)


@recommendations_bp.route('/projects/<uuid:project_id>/recommendations', methods=['GET'])
@jwt_required()
def list_recommendations(project_id):
    """Свободные задачи, которые подходят мне больше всего. ?limit=5 (1–20).
    Ответ: {items: [{task, score, reason}], has_profile}."""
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
    candidates = [(task, [link.tag.name for link in task.tag_links]) for task in tasks]
    best = recommend(candidates, profile, datetime.now(timezone.utc), limit)

    counts = _comment_counts([task.id for task, _, _ in best])
    return jsonify({
        "items": [
            {"task": {**_task_dict(task, counts.get(task.id, 0)),
                      "my_permissions": sorted(group_perms.get(task.group_id, project_perms))},
             "score": round(score, 3),
             "reason": reason}
            for task, score, reason in best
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
