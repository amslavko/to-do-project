"""Шаг 12 (ML-3): рекомендации, «беру задачу», мой профиль навыков.

Запуск:
    docker compose exec backend python scripts/smoke_step12.py
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = os.getenv("API_URL", "http://localhost:5000")
failures = []


def call(method, path, body=None, token=None):
    """Возвращает (http_статус, json_или_None)."""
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
    except ValueError:                      # сервер вернул не JSON (обычно это ошибка 500 — смотри docker compose logs backend)
        return status, {"error": "не JSON", "body": raw[:200].decode(errors="replace")}


def check(name, condition, details=None):
    print(("PASS  " if condition else "FAIL  ") + name)
    if not condition:
        failures.append(name)
        if details is not None:
            print("      получили:", details)


def register(prefix):
    suffix = uuid.uuid4().hex[:8]
    status, data = call("POST", "/api/auth/register", {
        "username": f"{prefix}_{suffix}",
        "email": f"{prefix}_{suffix}@example.com",
        "password": "123456",
    })
    if status != 200:
        sys.exit(f"Не удалось зарегистрироваться ({status}): {data}\n"
                 "Проверьте, что бэкенд запущен и миграция применена.")
    return data["token"], data["user"]["id"], data["user"]["username"]


def must(status_expected, method, path, body=None, token=None):
    status, data = call(method, path, body, token)
    if status != status_expected:
        sys.exit(f"Подготовка сценария сломалась: {method} {path} -> {status}, ждали {status_expected}: {data}\n"
                 "Если это 404 на /comments — проверьте, что в app/__init__.py убраны '# ' у строк comments_bp.")
    return data


owner, owner_id, _ = register("owner")
dev, dev_id, dev_name = register("dev")
viewer, viewer_id, _ = register("viewer")
outsider, outsider_id, _ = register("outsider")
stranger, _, _ = register("stranger")

print("--- подготовка")
pid = must(201, "POST", "/api/projects/", {"name": "Step12 smoke"}, owner)["id"]
gid = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)["id"]
for token in (dev, viewer, outsider):
    invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
    must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, token)
developer = must(201, "POST", f"/api/groups/{gid}/roles",
                 {"name": "Developer", "permissions": ["task.view_all", "task.complete", "comment.write"]}, owner)
watcher = must(201, "POST", f"/api/groups/{gid}/roles", {"name": "Watcher", "permissions": ["task.view_all"]}, owner)
must(201, "POST", f"/api/groups/{gid}/members", {"user_id": dev_id, "role_id": developer["id"]}, owner)
must(201, "POST", f"/api/groups/{gid}/members", {"user_id": viewer_id, "role_id": watcher["id"]}, owner)
# outsider — участник проекта, но не группы: свободные задачи группы не видит

def new_task(title, **extra):
    return must(201, "POST", f"/api/projects/{pid}/tasks", {"title": title, "group_id": gid, **extra}, owner)

free = new_task("Свободная docker", tags=["docker"])
urgent = new_task("Срочная", priority="critical", tags=["api"])
taken = new_task("Уже взята", assignee_ids=[owner_id], tags=["docker"])
finished = new_task("Сделана", tags=["docker"])
must(200, "PATCH", f"/api/tasks/{finished['id']}/status", {"status": "done"}, owner)
project_task = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Задача проекта без группы"}, owner)

print("--- рекомендации")
status, recs = call("GET", f"/api/projects/{pid}/recommendations?limit=10", token=dev)
ids = [i["task"]["id"] for i in recs["items"]] if status == 200 else []
check("только свободные видимые задачи (без исполнителя, не сделанные, из видимых групп)",
      status == 200 and sorted(ids) == sorted([free["id"], urgent["id"]]), recs)
check("новичок: профиля нет, срочная задача первой с причиной urgent",
      status == 200 and recs["has_profile"] is False and ids[0] == urgent["id"]
      and recs["items"][0]["reason"]["kind"] == "urgent", recs)
check("у задачи в рекомендации есть теги и my_permissions",
      status == 200 and all("tags" in i["task"] and "my_permissions" in i["task"] for i in recs["items"]), recs)
check("у обычной свободной задачи причина free",
      status == 200 and any(i["reason"]["kind"] == "free" for i in recs["items"] if i["task"]["id"] == free["id"]), recs)
status, recs = call("GET", f"/api/projects/{pid}/recommendations", token=outsider)
check("участник не из группы свободных задач группы не видит -> пустой список",
      status == 200 and recs["items"] == [], recs)
status, recs = call("GET", f"/api/projects/{pid}/recommendations?limit=1", token=dev)
check("?limit=1 -> одна рекомендация", status == 200 and len(recs["items"]) == 1, recs)
for bad in ("0", "21", "abc"):
    status, _ = call("GET", f"/api/projects/{pid}/recommendations?limit={bad}", token=dev)
    check(f"?limit={bad} -> 400", status == 400)
status, _ = call("GET", f"/api/projects/{pid}/recommendations", token=stranger)
check("не участник проекта -> 404", status == 404)

print("--- «беру задачу»")
status, got = call("POST", f"/api/tasks/{free['id']}/take", token=viewer)
check("без task.complete/edit/assign взять нельзя -> 403", status == 403)
status, _ = call("POST", f"/api/tasks/{free['id']}/take", token=outsider)
check("невидимую задачу взять нельзя -> 404", status == 404)
status, got = call("POST", f"/api/tasks/{free['id']}/take", token=dev)
check("dev берёт задачу -> 200, он исполнитель, статус «В работе»",
      status == 200 and [a["user_id"] for a in got["assignees"]] == [dev_id] and got["status"] == "in_progress", got)
status, history = call("GET", f"/api/tasks/{free['id']}/history", token=dev)
check("в истории: dev перевёл в работу",
      status == 200 and history[-1]["to_status"] == "in_progress" and history[-1]["user_id"] == dev_id, history)
status, again = call("POST", f"/api/tasks/{free['id']}/take", token=dev)
check("взять свою задачу повторно — ничего не ломается -> 200", status == 200 and len(again["assignees"]) == 1, again)
status, _ = call("POST", f"/api/tasks/{taken['id']}/take", token=dev)
check("задачу с другим исполнителем -> 409", status == 409)
status, _ = call("POST", f"/api/tasks/{finished['id']}/take", token=dev)
check("сделанную задачу -> 409", status == 409)
status, recs = call("GET", f"/api/projects/{pid}/recommendations?limit=10", token=dev)
check("взятая задача пропала из рекомендаций", status == 200
      and free["id"] not in [i["task"]["id"] for i in recs["items"]], recs)

print("--- мой профиль навыков")
status, skills = call("GET", f"/api/projects/{pid}/me/skills", token=dev)
check("до первой сделанной задачи: tasks_done = 0, тегов нет",
      status == 200 and skills["tasks_done"] == 0 and skills["tags"] == [], skills)
must(200, "PATCH", f"/api/tasks/{free['id']}/status", {"status": "done"}, dev)
status, skills = call("GET", f"/api/projects/{pid}/me/skills", token=dev)
cell = skills["tags"][0] if status == 200 and skills["tags"] else {}
check("после сделанной задачи: tasks_done = 1, тег docker с полями профиля",
      status == 200 and skills["tasks_done"] == 1 and cell.get("tag") == "docker"
      and {"tasks", "speed", "median_hours", "team_median_hours", "reopen_rate"} <= set(cell), skills)
check("внутренняя оценка skill наружу не отдаётся", "skill" not in cell, cell)
status, recs = call("GET", f"/api/projects/{pid}/recommendations", token=dev)
check("теперь у dev есть профиль (has_profile)", status == 200 and recs["has_profile"] is True, recs)
status, skills = call("GET", f"/api/projects/{pid}/me/skills", token=outsider)
check("у другого человека — только его собственный (пустой) профиль",
      status == 200 and skills["tasks_done"] == 0 and skills["tags"] == [], skills)
status, _ = call("GET", f"/api/projects/{pid}/me/skills", token=stranger)
check("не участник проекта -> 404", status == 404)

must(200, "DELETE", f"/api/projects/{pid}", None, owner)
print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
