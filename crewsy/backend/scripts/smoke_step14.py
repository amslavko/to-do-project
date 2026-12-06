"""Шаг 14 (ML-5): место «прокачай навык» в рекомендациях и журнал показов.

Запуск:
    docker compose exec backend python scripts/smoke_step14.py

Две части: выбор задачи для исследования (без базы) и API + журнал показов (через базу проверяем,
что записалось: наружу журнал не отдаётся).
"""
import json
import os
import random
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from app.ml import recommend as rec  # noqa: E402
from app.ml.impressions import stats  # noqa: E402
from app.models import RecommendationImpression  # noqa: E402

BASE = os.getenv("API_URL", "http://localhost:5000")
failures = []


def check(name, condition, details=None):
    print(("PASS  " if condition else "FAIL  ") + name)
    if not condition:
        failures.append(name)
        if details is not None:
            print("      получили:", details)


# ============================== выбор задачи (без базы) ==============================

print("--- Thompson sampling")
now = datetime(2026, 6, 1, tzinfo=timezone.utc)


def fake(tags, priority="medium"):
    return (SimpleNamespace(priority=priority, due_at=None, created_at=now), 0.0, None, tags)


profile = {"docker": {"tasks": 10, "skill": -0.3},      # знакомый тег — не для учёбы
           "redis": {"tasks": 2, "skill": -0.5},        # мало задач, но получается быстро
           "api": {"tasks": 2, "skill": 0.5}}           # мало задач, получается медленно
docker, redis, api, urgent = fake(["docker"]), fake(["redis"]), fake(["api"]), fake(["redis"], "critical")
picks = [rec.explore_pick([docker, redis, api, urgent], profile, now, random.Random(i))[0] for i in range(300)]
n_redis, n_api = sum(p is redis[0] for p in picks), sum(p is api[0] for p in picks)
check("знакомый тег (≥ 3 задач) и срочная задача для учёбы не предлагаются", n_redis + n_api == len(picks))
check("чаще предлагается тег, где первые задачи получились (redis), чем где не получились (api)",
      n_redis > 2 * n_api, (n_redis, n_api))
check("тот же rng — тот же выбор (список не прыгает при обновлении страницы)",
      rec.explore_pick([redis, api], profile, now, random.Random("u:p:2026-06-01"))[0]
      is rec.explore_pick([redis, api], profile, now, random.Random("u:p:2026-06-01"))[0])
check("нет задач с новыми тегами -> места для исследования нет",
      rec.explore_pick([docker], profile, now, random.Random(0)) is None)


# ============================== API и журнал ==============================

def call(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    path = urllib.parse.quote(path, safe="/?&=%,:+-_.~")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            raw, status = resp.read(), resp.status
    except urllib.error.HTTPError as err:
        raw, status = err.read(), err.code
    try:
        return status, (json.loads(raw) if raw else None)
    except ValueError:                      # не JSON (обычно 500 — смотри docker compose logs backend)
        return status, {"error": "не JSON", "body": raw[:200].decode(errors="replace")}


def register(prefix):
    suffix = uuid.uuid4().hex[:8]
    status, data = call("POST", "/api/auth/register", {
        "username": f"{prefix}_{suffix}", "email": f"{prefix}_{suffix}@example.com", "password": "123456"})
    if status != 200:
        sys.exit(f"Не удалось зарегистрироваться ({status}): {data}\nПроверьте, что бэкенд запущен.")
    return data["token"], data["user"]["id"]


def must(status_expected, method, path, body=None, token=None):
    status, data = call(method, path, body, token)
    if status != status_expected:
        sys.exit(f"Подготовка сценария сломалась: {method} {path} -> {status}, ждали {status_expected}: {data}")
    return data


owner, owner_id = register("owner")
dev, dev_id = register("dev")
newbie, newbie_id = register("newbie")

print("--- подготовка")
pid = must(201, "POST", "/api/projects/", {"name": "Step14 smoke"}, owner)["id"]
gid = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)["id"]
developer = must(201, "POST", f"/api/groups/{gid}/roles",
                 {"name": "Developer", "permissions": ["task.view_all", "task.complete", "comment.write"]}, owner)
for token, user_id in ((dev, dev_id), (newbie, newbie_id)):
    invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
    must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, token)
    must(201, "POST", f"/api/groups/{gid}/members", {"user_id": user_id, "role_id": developer["id"]}, owner)


def new_task(title, **extra):
    return must(201, "POST", f"/api/projects/{pid}/tasks", {"title": title, "group_id": gid, **extra}, owner)


for i in range(3):                                       # история dev: 3 задачи с #docker
    done = new_task(f"Сделанная docker {i}", tags=["docker"], assignee_ids=[dev_id])
    must(200, "PATCH", f"/api/tasks/{done['id']}/status", {"status": "done"}, dev)
free_docker = [new_task(f"Свободная docker {i}", tags=["docker"]) for i in range(4)]
learn_redis = new_task("Новая для dev: redis", tags=["redis"], priority="low")
urgent_redis = new_task("Срочная redis", tags=["redis"], priority="critical")

print("--- место «прокачай навык»")
status, recs = call("GET", f"/api/projects/{pid}/recommendations", token=dev)
items = recs["items"] if status == 200 else []
kinds = [i["reason"]["kind"] for i in items]
check("5 рекомендаций, последнее место — explore, остальные — нет",
      len(items) == 5 and kinds[-1] == "explore" and "explore" not in kinds[:-1], kinds)
last = items[-1] if items else {}
check("для учёбы — несрочная задача с новым тегом: tag = redis, tasks = 0",
      last.get("task", {}).get("id") == learn_redis["id"]
      and last.get("reason") == {"kind": "explore", "tag": "redis", "tasks": 0}, last)
status, again = call("GET", f"/api/projects/{pid}/recommendations", token=dev)
check("повторный запрос в тот же день — тот же список",
      status == 200 and [i["task"]["id"] for i in again["items"]] == [i["task"]["id"] for i in items])
status, short = call("GET", f"/api/projects/{pid}/recommendations?limit=2", token=dev)
check("?limit=2 -> места для исследования нет",
      status == 200 and all(i["reason"]["kind"] != "explore" for i in short["items"]), short)
status, fresh = call("GET", f"/api/projects/{pid}/recommendations", token=newbie)
check("у новичка без профиля места для исследования нет (для него новое всё)",
      status == 200 and fresh["has_profile"] is False
      and all(i["reason"]["kind"] != "explore" for i in fresh["items"]), fresh)

print("--- журнал показов")
app = create_app()
with app.app_context():
    rows = {str(r.task_id): r for r in RecommendationImpression.query.filter_by(user_id=uuid.UUID(dev_id))}
    top = str(items[0]["task"]["id"]) if items else None
    check("каждая показанная задача — одна строка (повторы не плодят строки)", len(rows) == 5, len(rows))
    check("повторные показы считаются: первая задача показана 3 раза (5 + 5 + 2)",
          top in rows and rows[top].times_shown == 3, top and rows.get(top) and rows[top].times_shown)
    check("в журнале причина и место: explore на 5-м месте",
          learn_redis["id"] in rows and rows[learn_redis["id"]].reason == "explore"
          and rows[learn_redis["id"]].position == 5)
must(200, "POST", f"/api/tasks/{learn_redis['id']}/take", None, dev)
must(200, "POST", f"/api/tasks/{urgent_redis['id']}/take", None, newbie)
with app.app_context():
    rows = {str(r.task_id): r for r in RecommendationImpression.query.filter_by(user_id=uuid.UUID(dev_id))}
    check("dev взял рекомендованную задачу -> taken_at записан только у неё",
          rows[learn_redis["id"]].taken_at is not None
          and all(r.taken_at is None for tid, r in rows.items() if tid != learn_redis["id"]))
    summary = stats(uuid.UUID(pid))
    check("сводка: за причинами меньше 3 человек — цифры скрыты (приватность)",
          summary and all(m.get("hidden") for m in summary.values()), summary)

must(200, "DELETE", f"/api/projects/{pid}", None, owner)
with app.app_context():
    left = RecommendationImpression.query.filter_by(project_id=uuid.UUID(pid)).count()
    check("проект удалён -> журнал проекта удалён", left == 0, left)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
