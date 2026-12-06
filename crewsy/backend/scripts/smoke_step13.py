"""Шаг 13 (ML-4): прогноз времени задачи и риск опоздать.

Запуск:
    docker compose exec backend python scripts/smoke_step13.py

Две части: сама модель (без базы, на придуманных данных с известным ответом) и API.
"""
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ml import model as time_model  # noqa: E402

BASE = os.getenv("API_URL", "http://localhost:5000")
failures = []


def check(name, condition, details=None):
    print(("PASS  " if condition else "FAIL  ") + name)
    if not condition:
        failures.append(name)
        if details is not None:
            print("      получили:", details)


# ============================== модель ==============================

print("--- модель (придуманные данные)")
start = datetime(2026, 1, 1, tzinfo=timezone.utc)
records = []
for i in range(80):
    # fast делает #docker за ~4 ч, slow — за ~16 ч; #api оба за ~8 ч
    user = "fast" if i % 2 == 0 else "slow"
    tag = "docker" if i % 4 < 2 else "api"
    hours = (4.0 if user == "fast" else 16.0) if tag == "docker" else 8.0
    hours *= 1.0 + 0.1 * math.sin(i)                     # немного «шума», но без случайности
    started = start + timedelta(hours=6 * i)
    records.append({"user_id": user, "tags": [tag], "priority": "medium", "workload": 0,
                    "started_at": started, "done_at": started + timedelta(hours=hours),
                    "duration_hours": hours})

check("мало записей (< MIN_TRAIN_ROWS) -> модель не обучается, работает правило профиля",
      time_model.fit(records[:time_model.MIN_TRAIN_ROWS - 1]) is None)
bundle = time_model.fit(records)
check("на 80 записях модель обучилась и выбрала одного из кандидатов",
      bundle is not None and bundle["kind"] in time_model.CANDIDATES and bundle["rows"] == 80,
      bundle and {k: v for k, v in bundle.items() if k != "model"})
_, _, history = time_model.training_rows(records)
predictor = time_model.Predictor(history, bundle)
fast, slow = predictor.predict_log([("fast", ["docker"], "medium", 0), ("slow", ["docker"], "medium", 0)])
check("модель знает, что fast делает #docker быстрее slow (≈4 ч против ≈16 ч)",
      math.exp(fast) < 6 < 11 < math.exp(slow), (math.exp(fast), math.exp(slow)))
low, high = predictor.interval(fast)
check("80%-интервал содержит прогноз", low < math.exp(fast) < high, (low, high))
rule = time_model.Predictor(history, None)
check("без модели source = profile, с моделью — model",
      rule.source == "profile" and predictor.source == "model")

mu = math.log(8.0)
p_soon = rule.late_probability(mu, 0, 4)
p_later = rule.late_probability(mu, 0, 40)
check("чем больше времени до срока, тем меньше риск опоздать", 0 < p_later < 0.5 < p_soon < 1, (p_soon, p_later))
check("срок прошёл -> риск 1", rule.late_probability(mu, 0, -1) == 1.0)
check("срок тот же, прошло 6 ч, а задача не готова -> риск выше, чем в начале",
      rule.late_probability(mu, 6, 4) > rule.late_probability(mu, 0, 10))


# ============================== API ==============================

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


def iso(delta):
    return (datetime.now(timezone.utc) + delta).isoformat()


owner, owner_id = register("owner")
dev, dev_id = register("dev")
outsider, _ = register("outsider")
stranger, _ = register("stranger")

print("--- подготовка")
pid = must(201, "POST", "/api/projects/", {"name": "Step13 smoke"}, owner)["id"]
gid = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)["id"]
for token in (dev, outsider):
    invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
    must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, token)
developer = must(201, "POST", f"/api/groups/{gid}/roles",
                 {"name": "Developer", "permissions": ["task.view_all", "task.complete", "comment.write"]}, owner)
must(201, "POST", f"/api/groups/{gid}/members", {"user_id": dev_id, "role_id": developer["id"]}, owner)


def new_task(title, **extra):
    return must(201, "POST", f"/api/projects/{pid}/tasks", {"title": title, "group_id": gid, **extra}, owner)


soon = new_task("Срок через час", assignee_ids=[dev_id], due_at=iso(timedelta(hours=1)), tags=["docker"])
relaxed = new_task("Срок через месяц", assignee_ids=[dev_id], due_at=iso(timedelta(days=30)), tags=["docker"])
late = new_task("Срок вчера", assignee_ids=[dev_id], due_at=iso(timedelta(days=-1)))
no_due = new_task("Без срока", assignee_ids=[dev_id])
owners = new_task("Задача владельца", assignee_ids=[owner_id], due_at=iso(timedelta(hours=1)))
finished = new_task("Сделана", assignee_ids=[dev_id], due_at=iso(timedelta(hours=1)))
must(200, "PATCH", f"/api/tasks/{finished['id']}/status", {"status": "done"}, dev)
free = new_task("Свободная", tags=["docker"])
must(200, "PATCH", f"/api/tasks/{soon['id']}/status", {"status": "in_progress"}, dev)

print("--- риск опоздать (/risks)")
status, risks = call("GET", f"/api/projects/{pid}/risks", token=dev)
by_id = {i["task_id"]: i for i in risks["items"]} if status == 200 else {}
check("только мои незавершённые задачи со сроком",
      status == 200 and set(by_id) == {soon["id"], relaxed["id"], late["id"]}, risks)
check("маленький проект: source = profile (модели ещё нет)", status == 200 and risks["source"] == "profile", risks)
check("срок через час -> high, через месяц -> low, прошёл -> overdue",
      by_id.get(soon["id"], {}).get("level") == "high" and by_id.get(relaxed["id"], {}).get("level") == "low"
      and by_id.get(late["id"], {}).get("level") == "overdue", by_id)
check("самые рискованные — первыми",
      status == 200 and [i["probability"] for i in risks["items"]]
      == sorted([i["probability"] for i in risks["items"]], reverse=True), risks)
check("у задачи в работе считается, сколько уже прошло; у todo — 0",
      0 <= by_id.get(soon["id"], {}).get("elapsed_hours", -1) < 1
      and by_id.get(relaxed["id"], {}).get("elapsed_hours") == 0, by_id)
check("одна задача, закрытая сразу после создания, не делает прогноз «15 минут» (сглаживание к 8 ч)",
      all(i["predicted_hours"] > 2 and "left_hours" in i for i in by_id.values()), by_id)
status, risks = call("GET", f"/api/projects/{pid}/risks", token=owner)
check("владелец видит риск только своих задач (чужие прогнозы не отдаются)",
      status == 200 and [i["task_id"] for i in risks["items"]] == [owners["id"]], risks)
status, risks = call("GET", f"/api/projects/{pid}/risks", token=outsider)
check("у участника без задач — пустой список", status == 200 and risks["items"] == [], risks)
status, _ = call("GET", f"/api/projects/{pid}/risks", token=stranger)
check("не участник проекта -> 404", status == 404)

print("--- прогноз по задаче (/estimate)")
status, est = call("GET", f"/api/tasks/{soon['id']}/estimate", token=dev)
check("моя задача: прогноз, интервал, assigned_to_me, риск high",
      status == 200 and est["low_hours"] < est["predicted_hours"] < est["high_hours"]
      and est["assigned_to_me"] is True and est["risk"]["level"] == "high" and est["source"] == "profile", est)
status, est = call("GET", f"/api/tasks/{free['id']}/estimate", token=dev)
check("свободная задача без срока: «если возьму» — прогноз есть, риска нет",
      status == 200 and est["assigned_to_me"] is False and est["risk"] is None and est["predicted_hours"] > 0, est)
status, est = call("GET", f"/api/tasks/{finished['id']}/estimate", token=dev)
check("сделанная задача -> риска нет", status == 200 and est["risk"] is None, est)
status, _ = call("GET", f"/api/tasks/{free['id']}/estimate", token=outsider)
check("невидимая задача -> 404", status == 404)
status, _ = call("GET", f"/api/tasks/{free['id']}/estimate", token=stranger)
check("не участник проекта -> 404", status == 404)

print("--- рекомендации")
status, recs = call("GET", f"/api/projects/{pid}/recommendations", token=dev)
check("у рекомендации есть мой прогноз predicted_hours",
      status == 200 and recs["items"] and all(i["predicted_hours"] > 0 for i in recs["items"]), recs)

must(200, "DELETE", f"/api/projects/{pid}", None, owner)
print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
