"""Записи о работе — данные, на которых учатся рекомендации (шаг 11, ML-2).

Одна запись = один исполнитель × одна СДЕЛАННАЯ задача (задача с двумя исполнителями даёт две записи).

Как считается время работы (см. docs/ml-recommendations-plan.md, раздел 2):
  * начало  — первый переход задачи в in_progress;
              если его не было — когда этого человека назначили; если и этого нет — создание задачи;
  * конец   — последний переход в done (task.completed_at);
  * duration_hours — конец минус начало (не меньше 0).
Ещё в записи:
  * reopen_count — сколько раз задачу возвращали из done;
  * overdue      — сделана позже срока (если срок был);
  * workload     — сколько ДРУГИХ задач этот человек в момент начала уже делал (его загрузка).

Функции ничего не пишут в базу — только читают.
"""
import bisect
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy.orm import selectinload

from app.models import Task, TaskAssignee, TaskTag

CSV_FIELDS = [
    "task_id", "user_id", "username", "group_id", "tags", "priority",
    "created_at", "started_at", "done_at", "duration_hours", "reopen_count", "overdue", "workload",
]


def _utc(dt):
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _load_tasks(project_id):
    return (
        Task.query.filter(Task.project_id == project_id)
        .options(
            selectinload(Task.status_events),
            selectinload(Task.assignees).joinedload(TaskAssignee.user),
            selectinload(Task.tag_links).joinedload(TaskTag.tag),
        )
        .all()
    )


def _started_at(task, assignee):
    """Когда этот человек начал задачу (правила — в начале файла)."""
    for event in task.status_events:                  # события уже отсортированы по времени
        if event.to_status == "in_progress":
            return _utc(event.created_at)
    if assignee.assigned_at is not None:
        return _utc(assignee.assigned_at)
    return _utc(task.created_at)


def _done_at(task):
    if task.completed_at is not None:
        return _utc(task.completed_at)
    done = [e.created_at for e in task.status_events if e.to_status == "done"]
    return _utc(done[-1]) if done else None


def work_records(project_id, now=None):
    """Все записи о работе проекта (список словарей, поля — CSV_FIELDS)."""
    now = _utc(now) or datetime.now(timezone.utc)
    tasks = _load_tasks(project_id)

    # интервалы работы каждого человека — для загрузки (workload)
    intervals = defaultdict(list)                     # user_id -> [(начало, конец)]
    raw = []
    for task in tasks:
        if task.status == "todo":
            continue
        tags = sorted(link.tag.name for link in task.tag_links)
        done_at = _done_at(task) if task.status == "done" else None
        reopen_count = sum(1 for e in task.status_events if e.from_status == "done")
        for assignee in task.assignees:
            started = _started_at(task, assignee)
            intervals[assignee.user_id].append((started, done_at or now))
            if done_at is not None:
                raw.append((task, assignee, tags, started, done_at, reopen_count))

    # для каждого человека: отсортированные начала и концы его задач
    starts = {uid: sorted(s for s, _ in items) for uid, items in intervals.items()}
    ends = {uid: sorted(e for _, e in items) for uid, items in intervals.items()}

    records = []
    for task, assignee, tags, started, done_at, reopen_count in raw:
        uid = assignee.user_id
        # начались до этого момента минус уже закончились к нему, минус сама эта задача
        workload = bisect.bisect_right(starts[uid], started) - bisect.bisect_right(ends[uid], started) - 1
        due = _utc(task.due_at)
        records.append({
            "task_id": str(task.id),
            "user_id": str(uid),
            "username": assignee.user.username,
            "group_id": str(task.group_id) if task.group_id else None,
            "tags": tags,
            "priority": task.priority,
            "created_at": _utc(task.created_at),
            "started_at": started,
            "done_at": done_at,
            "duration_hours": max(0.0, (done_at - started).total_seconds() / 3600),
            "reopen_count": reopen_count,
            "overdue": bool(due and done_at > due),
            "workload": max(0, workload),
        })
    records.sort(key=lambda r: r["done_at"])
    return records


def record_to_row(record):
    """Запись -> строка CSV (даты в ISO, теги через пробел)."""
    row = dict(record)
    for key in ("created_at", "started_at", "done_at"):
        row[key] = row[key].isoformat() if row[key] else ""
    row["tags"] = " ".join(row["tags"])
    row["duration_hours"] = round(row["duration_hours"], 3)
    row["overdue"] = int(row["overdue"])
    return row
