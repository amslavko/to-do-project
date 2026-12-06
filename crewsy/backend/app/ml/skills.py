"""Профиль навыков: «человек × тег» (шаг 12, ML-3, уровень 2 плана).

Идея: для каждой сделанной задачи смотрим, насколько человек сделал её быстрее или медленнее,
чем обычно делают задачи с такими тегами в этой команде. Усредняем по тегам — получаем навык.

Как считается (всё в логарифмах времени — так «вдвое быстрее» и «вдвое медленнее» симметричны):
  1. база тега   b_t = медиана log(часов) у всех записей с тегом t;
  2. отклонение  r   = log(часов) − среднее b_t по тегам задачи
                       − поправка на приоритет (срочные задачи все делают быстрее)
                       + 0.4 × число переоткрытий (быстро, но с переделками — это не «быстро»);
  3. навык       s_ut = Σ w·r / (Σ w + k)  по задачам человека u с тегом t, где
                 w = 0.5^(возраст в днях / 90)  — старые задачи весят меньше (люди учатся),
                 k = 3 — байесовское сглаживание: пока задач мало, навык тянется к 0 (= как вся команда).
     s < 0 — быстрее команды, s > 0 — медленнее. speed = e^s: 0.6 значит «на 40% быстрее».

Профили считаются для всего проекта сразу и кэшируются, пока в проекте не поменяется история статусов.
"""
import math
import threading
from collections import defaultdict
from datetime import datetime, timezone
from statistics import median

from sqlalchemy import func

from app import db
from app.ml.features import work_records
from app.models import Task, TaskAssignee, TaskStatusEvent, TaskTag

HALF_LIFE_DAYS = 90
PRIOR_STRENGTH = 3.0
REOPEN_PENALTY = 0.4
MIN_HOURS = 0.25

_cache = {}
_cache_lock = threading.Lock()


def _log_hours(record):
    return math.log(max(MIN_HOURS, record["duration_hours"]))


def build_profiles(records, now=None):
    """records -> (profiles, team).
    profiles: {user_id: {tag: {tasks, skill, speed, median_hours, team_median_hours, reopen_rate}}}
    team:     {tag: {tasks, median_hours}}"""
    now = now or datetime.now(timezone.utc)
    if not records:
        return {}, {}

    by_tag = defaultdict(list)
    for r in records:
        for tag in r["tags"]:
            by_tag[tag].append(r)
    base = {tag: median(_log_hours(r) for r in items) for tag, items in by_tag.items()}

    def residual(r):
        if not r["tags"]:
            return None
        return _log_hours(r) - sum(base[t] for t in r["tags"]) / len(r["tags"])

    # поправка на приоритет: типичное отклонение задач этого приоритета у всей команды
    by_priority = defaultdict(list)
    for r in records:
        value = residual(r)
        if value is not None:
            by_priority[r["priority"]].append(value)
    priority_shift = {p: median(v) for p, v in by_priority.items()}

    sums = defaultdict(lambda: defaultdict(lambda: {"wr": 0.0, "w": 0.0, "n": 0, "hours": [], "reopened": 0}))
    for r in records:
        value = residual(r)
        if value is None:
            continue
        value += REOPEN_PENALTY * r["reopen_count"] - priority_shift.get(r["priority"], 0.0)
        age_days = max(0.0, (now - r["done_at"]).total_seconds() / 86400)
        weight = 0.5 ** (age_days / HALF_LIFE_DAYS)
        for tag in r["tags"]:
            cell = sums[r["user_id"]][tag]
            cell["wr"] += weight * value
            cell["w"] += weight
            cell["n"] += 1
            cell["hours"].append(r["duration_hours"])
            cell["reopened"] += 1 if r["reopen_count"] else 0

    team = {tag: {"tasks": len(items), "median_hours": round(median(r["duration_hours"] for r in items), 1)}
            for tag, items in by_tag.items()}
    profiles = {}
    for user_id, tags in sums.items():
        profiles[user_id] = {}
        for tag, cell in tags.items():
            skill = cell["wr"] / (cell["w"] + PRIOR_STRENGTH)
            profiles[user_id][tag] = {
                "tasks": cell["n"],
                "skill": round(skill, 4),
                "speed": round(math.exp(skill), 3),
                "median_hours": round(median(cell["hours"]), 1),
                "team_median_hours": team[tag]["median_hours"],
                "reopen_rate": round(cell["reopened"] / cell["n"], 3),
            }
    return profiles, team


def project_signature(project_id):
    """Меняется, когда в проекте меняется история статусов, задачи, исполнители или теги,
    а также раз в день (старые задачи постепенно весят меньше)."""
    def count(model, column):
        return (db.session.query(func.count(column)).join(Task, Task.id == model.task_id)
                .filter(Task.project_id == project_id).scalar())
    last_event = (db.session.query(func.max(TaskStatusEvent.created_at))
                  .join(Task, Task.id == TaskStatusEvent.task_id)
                  .filter(Task.project_id == project_id).scalar())
    tasks = db.session.query(func.count(Task.id)).filter(Task.project_id == project_id).scalar()
    return (count(TaskStatusEvent, TaskStatusEvent.id), last_event, tasks,
            count(TaskAssignee, TaskAssignee.id), count(TaskTag, TaskTag.tag_id),
            datetime.now(timezone.utc).date())


def project_profiles(project_id):
    """Профили всех людей проекта (с кэшем). Возвращает (profiles, team)."""
    key = str(project_id)
    signature = project_signature(project_id)
    with _cache_lock:
        cached = _cache.get(key)
        if cached and cached[0] == signature:
            return cached[1], cached[2]
    profiles, team = build_profiles(work_records(project_id))
    with _cache_lock:
        _cache[key] = (signature, profiles, team)
    return profiles, team


def forget(project_id=None):
    """Сбросить кэш (нужно, например, после правки тегов у старых задач)."""
    with _cache_lock:
        if project_id is None:
            _cache.clear()
        else:
            _cache.pop(str(project_id), None)
