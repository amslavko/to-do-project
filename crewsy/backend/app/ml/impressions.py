"""Журнал показов рекомендаций и его статистика (шаг 14, ML-5).

  log_shown(project_id, user_id, items)  — записать показ списка рекомендаций
  mark_taken(user_id, task_id)            — человек взял задачу по кнопке «Беру»
  stats(project_id)                        — сводка для `flask ml stats`: по каждой причине
                                             сколько предложено, сколько взяли, как потом сделали

Повторный показ той же задачи тому же человеку не создаёт новую строку, а увеличивает times_shown
(INSERT ... ON CONFLICT в PostgreSQL — безопасно, даже если два запроса пришли одновременно).
"""
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from statistics import median

from sqlalchemy.dialects.postgresql import insert

from app import db
from app.ml.features import work_records
from app.models import RecommendationImpression

MIN_USERS_FOR_STATS = 3     # сводку по причине показываем, если за ней хотя бы 3 человека


def log_shown(project_id, user_id, items, now=None):
    """items: [(task, score, reason)] в порядке показа."""
    if not items:
        return
    now = now or datetime.now(timezone.utc)
    rows = [{"id": uuid.uuid4(), "project_id": project_id, "user_id": user_id, "task_id": task.id,
             "reason": reason["kind"], "position": position, "times_shown": 1,
             "first_shown_at": now, "last_shown_at": now}
            for position, (task, _, reason) in enumerate(items, start=1)]
    stmt = insert(RecommendationImpression).values(rows)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_recommendation_impression_user_task",
        set_={"times_shown": RecommendationImpression.times_shown + 1,
              "last_shown_at": stmt.excluded.last_shown_at,
              "reason": stmt.excluded.reason,
              "position": stmt.excluded.position},
        where=RecommendationImpression.taken_at.is_(None),
    )
    db.session.execute(stmt)
    db.session.commit()


def mark_taken(user_id, task_id, now=None):
    """Отметить, что человек взял задачу, которую ему рекомендовали (если рекомендовали). Без commit."""
    (RecommendationImpression.query
     .filter_by(user_id=user_id, task_id=task_id, taken_at=None)
     .update({"taken_at": now or datetime.now(timezone.utc)}))


def stats(project_id):
    """{reason: {offers, users, taken, rate, done, faster_share}} + «всего».
    faster_share — доля сделанных взятых задач, где человек был быстрее медианы команды по тегам задачи.
    Причины, за которыми меньше MIN_USERS_FOR_STATS человек, не раскрываются (hidden=True)."""
    rows = RecommendationImpression.query.filter_by(project_id=project_id).all()
    records = work_records(project_id)
    by_tag = defaultdict(list)
    for r in records:
        for tag in r["tags"]:
            by_tag[tag].append(r["duration_hours"])
    tag_median = {tag: median(values) for tag, values in by_tag.items()}
    outcome = {}
    for r in records:
        medians = [tag_median[t] for t in r["tags"]]
        if medians:
            outcome[(r["task_id"], r["user_id"])] = r["duration_hours"] < sum(medians) / len(medians)

    groups = defaultdict(list)
    for row in rows:
        groups[row.reason].append(row)
        groups["всего"].append(row)
    result = {}
    for reason, items in groups.items():
        users = {row.user_id for row in items}
        if len(users) < MIN_USERS_FOR_STATS:
            result[reason] = {"offers": len(items), "users": len(users), "hidden": True}
            continue
        taken = [row for row in items if row.taken_at is not None]
        finished = [outcome[key] for row in taken
                    if (key := (str(row.task_id), str(row.user_id))) in outcome]
        result[reason] = {
            "offers": len(items), "users": len(users), "taken": len(taken),
            "rate": len(taken) / len(items), "done": len(finished),
            "faster_share": sum(finished) / len(finished) if finished else None,
        }
    return result
