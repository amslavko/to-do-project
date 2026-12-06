"""Шаг 10 (ML-1): хештеги задач, фильтр по тегу, теги проекта, история статусов.

Запуск:
    docker compose exec backend python scripts/smoke_step10.py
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
stranger, _, _ = register("stranger")

print("--- подготовка")
project = must(201, "POST", "/api/projects/", {"name": "Step10 smoke"}, owner)
pid = project["id"]
group = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)
gid = group["id"]
invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, dev)
# dev в группе с ролью Member: может менять статус, но не править задачу
must(201, "POST", f"/api/groups/{gid}/members", {"user_id": dev_id}, owner)

print("--- хештеги при создании")
status, task = call("POST", f"/api/projects/{pid}/tasks",
                    {"title": "Docker для API", "group_id": gid, "assignee_ids": [dev_id],
                     "tags": ["  #Docker ", "API", "api", "CI CD"]}, owner)
check("создать задачу с тегами -> 201, теги нормализованы, без дублей, по алфавиту",
      status == 201 and task["tags"] == ["api", "ci-cd", "docker"], task)
tid = task["id"]
status, plain = call("POST", f"/api/projects/{pid}/tasks", {"title": "Без тегов"}, owner)
check("задача без тегов -> tags = []", status == 201 and plain["tags"] == [], plain)

for bad, why in ([["#"], "пустой"], [["a" * 31], "длиннее 30"], [["drop table;"], "запрещённые символы"],
                 [[f"t{i}" for i in range(11)], "больше 10"]):
    status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x", "tags": bad}, owner)
    check(f"тег: {why} -> 400", status == 400)
status, ok = call("POST", f"/api/projects/{pid}/tasks", {"title": "Особые", "tags": ["C#", "node.js", "c++", "Тестирование"]}, owner)
check("теги c#, node.js, c++ и кириллица разрешены", status == 201
      and ok["tags"] == sorted(["c#", "node.js", "c++", "тестирование"]), ok)

print("--- изменение тегов")
status, got = call("PATCH", f"/api/tasks/{tid}", {"tags": ["docker", "flask"]}, owner)
check("PATCH tags заменяет список", status == 200 and got["tags"] == ["docker", "flask"], got)
status, _ = call("PATCH", f"/api/tasks/{tid}", {"tags": ["python"]}, dev)
check("без task.edit теги не меняются -> 403", status == 403)
status, got = call("GET", f"/api/tasks/{tid}", token=dev)
check("исполнитель видит теги задачи", status == 200 and got["tags"] == ["docker", "flask"], got)

print("--- теги проекта")
status, tags = call("GET", f"/api/projects/{pid}/tags", token=dev)
names = [t["name"] for t in tags] if status == 200 else []
check("список тегов проекта: неиспользуемые (api, ci-cd) удалены", status == 200
      and "api" not in names and "ci-cd" not in names and {"docker", "flask", "c#"} <= set(names), tags)
check("у тега есть tasks_count", status == 200 and all(t["tasks_count"] >= 1 for t in tags), tags)
status, _ = call("GET", f"/api/projects/{pid}/tags", token=stranger)
check("не участник проекта -> 404", status == 404)

print("--- фильтр по тегу")
status, page = call("GET", f"/api/projects/{pid}/tasks?tag=%23Docker", token=owner)
check("?tag=#Docker находит задачу", status == 200 and [t["id"] for t in page["items"]] == [tid], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?tag=docker,c%23", token=owner)
check("?tag=docker,c# — любая из меток", status == 200 and page["total"] == 2, page)

print("--- история статусов")
must(200, "PATCH", f"/api/tasks/{tid}/status", {"status": "in_progress"}, dev)
must(200, "PATCH", f"/api/tasks/{tid}/status", {"status": "in_progress"}, dev)   # тот же статус — не событие
must(200, "PATCH", f"/api/tasks/{tid}/status", {"status": "done"}, dev)
must(200, "PATCH", f"/api/tasks/{tid}", {"status": "todo"}, owner)               # переоткрыли
status, history = call("GET", f"/api/tasks/{tid}/history", token=dev)
steps = [(e["from_status"], e["to_status"]) for e in history] if status == 200 else []
check("история: создание, в работу, готово, переоткрыта",
      steps == [(None, "todo"), ("todo", "in_progress"), ("in_progress", "done"), ("done", "todo")], history)
check("в истории записано, кто менял статус",
      status == 200 and history[1]["username"] == dev_name and history[3]["user_id"] == owner_id, history)
status, _ = call("GET", f"/api/tasks/{plain['id']}/history", token=dev)
check("история невидимой задачи -> 404", status == 404)

print("--- удаление")
status, _ = call("DELETE", f"/api/tasks/{ok['id']}", token=owner)
check("удалить задачу с тегами -> 200", status == 200)
status, res = call("DELETE", f"/api/groups/{gid}", token=owner)
check("удалить группу с задачей, у которой теги и история -> 200", status == 200 and res.get("deleted_tasks") == 1, res)
status, _ = call("DELETE", f"/api/projects/{pid}", token=owner)
check("удалить проект с тегами -> 200", status == 200)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
