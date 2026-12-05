"""Шаг 9: видимость задач, участники группы без приглашения, удаление группы с задачами, /auth/me.

Запуск:
    docker compose exec backend python scripts/smoke_step9.py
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
lead, lead_id, _ = register("lead")
stranger, stranger_id, _ = register("stranger")

print("--- /api/auth/me")
status, me = call("GET", "/api/auth/me", token=dev)
check("me -> 200 c данными аккаунта",
      status == 200 and me["id"] == dev_id and me["username"] == dev_name
      and me["projects_count"] == 0 and me["created_at"], me)
status, _ = call("GET", "/api/auth/me")
check("me без токена -> 401", status == 401)

print("--- подготовка")
project = must(201, "POST", "/api/projects/", {"name": "Step9 smoke"}, owner)
pid = project["id"]
group = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)
gid = group["id"]
for token in (dev, lead):
    invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
    must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, token)

print("--- список групп с моими правами")
status, groups = call("GET", f"/api/groups/project/{pid}", token=owner)
check("owner: my_role=Admin, есть task.view_all, members_count=1",
      status == 200 and groups[0]["my_role"] == "Admin" and "task.view_all" in groups[0]["my_permissions"]
      and groups[0]["members_count"] == 1, groups)
status, groups = call("GET", f"/api/groups/project/{pid}", token=dev)
check("dev (не в группе): my_role=None, прав нет", status == 200 and groups[0]["my_role"] is None
      and groups[0]["my_permissions"] == [], groups)

print("--- динамические роли группы и добавление участников")
developer = must(201, "POST", f"/api/groups/{gid}/roles", {"name": "Developer", "permissions": ["comment.write"]}, owner)
lead_role = must(201, "POST", f"/api/groups/{gid}/roles",
                 {"name": "Lead", "permissions": ["task.view_all", "task.complete", "task.assign", "comment.write"]}, owner)
status, m = call("POST", f"/api/groups/{gid}/members", {"user_id": dev_id, "role_id": developer["id"]}, owner)
check("добавить dev в группу с ролью Developer -> 201", status == 201 and m["role_name"] == "Developer", m)
status, _ = call("POST", f"/api/groups/{gid}/members", {"user_id": dev_id}, owner)
check("повторно -> 409", status == 409)
status, _ = call("POST", f"/api/groups/{gid}/members", {"user_id": stranger_id}, owner)
check("не участник проекта -> 400", status == 400)
status, _ = call("POST", f"/api/groups/{gid}/members", {"user_id": lead_id}, dev)
check("без member.manage -> 403", status == 403)
status, m = call("POST", f"/api/groups/{gid}/members", {"user_id": lead_id, "role_id": lead_role["id"]}, owner)
check("добавить lead с ролью Lead -> 201", status == 201 and m["role_name"] == "Lead", m)

print("--- видимость задач")
mine = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Для dev", "group_id": gid, "assignee_ids": [dev_id]}, owner)
other = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Для другого", "group_id": gid}, owner)
outside = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Задача проекта"}, owner)
status, page = call("GET", f"/api/projects/{pid}/tasks", token=dev)
check("dev видит только свою задачу", status == 200 and [t["id"] for t in page["items"]] == [mine["id"]], page)
status, _ = call("GET", f"/api/tasks/{other['id']}", token=dev)
check("dev не видит чужую задачу группы -> 404", status == 404)
status, page = call("GET", f"/api/projects/{pid}/tasks", token=lead)
check("lead (task.view_all в группе) видит все задачи группы, но не задачу проекта",
      status == 200 and sorted(t["id"] for t in page["items"]) == sorted([mine["id"], other["id"]]), page)
status, page = call("GET", f"/api/projects/{pid}/tasks", token=owner)
check("owner видит всё", status == 200 and page["total"] == 3, page)

print("--- права Developer / Lead")
status, _ = call("PATCH", f"/api/tasks/{mine['id']}/status", {"status": "done"}, dev)
check("Developer не меняет статус -> 403", status == 403)
status, _ = call("POST", f"/api/tasks/{mine['id']}/comments", {"content": "готово, проверьте"}, dev)
check("Developer пишет комментарий -> 201", status == 201)
status, got = call("PATCH", f"/api/tasks/{mine['id']}/status", {"status": "done"}, lead)
check("Lead ставит done -> 200", status == 200 and got["status"] == "done", got)

print("--- удаление группы вместе с задачами")
status, res = call("DELETE", f"/api/groups/{gid}", token=owner)
check("удалить группу -> 200, удалено 2 задачи", status == 200 and res.get("deleted_tasks") == 2, res)
status, _ = call("GET", f"/api/tasks/{mine['id']}", token=owner)
check("задача группы удалена -> 404", status == 404)
status, _ = call("GET", f"/api/tasks/{outside['id']}", token=owner)
check("задача проекта осталась -> 200", status == 200)

must(200, "DELETE", f"/api/projects/{pid}", None, owner)
print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
