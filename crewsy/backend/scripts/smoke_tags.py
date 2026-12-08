"""Удаление ненужных хештегов и ограничение длины имени пользователя.

Запуск:
    docker compose exec backend python scripts/smoke_tags.py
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


def check(name, condition, details=None):
    print(("PASS  " if condition else "FAIL  ") + name)
    if not condition:
        failures.append(name)
        if details is not None:
            print("      получили:", details)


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
    return data["token"]


def must(status_expected, method, path, body=None, token=None):
    status, data = call(method, path, body, token)
    if status != status_expected:
        sys.exit(f"Подготовка сценария сломалась: {method} {path} -> {status}, ждали {status_expected}: {data}")
    return data



print("--- имя пользователя")
suffix = uuid.uuid4().hex[:6]
status, res = call("POST", "/api/auth/register", {
    "username": "w" * 31, "email": f"long_{suffix}@example.com", "password": "123456"})
check("имя длиннее 30 символов -> 400", status == 400, (status, res))
status, res = call("POST", "/api/auth/register", {
    "username": f"{'w' * 24}{suffix}", "email": f"ok_{suffix}@example.com", "password": "123456"})
check("имя ровно 30 символов -> можно", status == 200, (status, res))

owner = register("owner")
member = register("member")
stranger = register("stranger")
pid = must(201, "POST", f"/api/projects/", {"name": "Tags smoke"}, owner)["id"]
invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, member)

t1 = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "One", "tags": ["junk", "api"]}, owner)["id"]
t2 = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Two", "tags": ["junk"]}, owner)["id"]
tags = {t["name"]: t for t in must(200, "GET", f"/api/projects/{pid}/tags", None, owner)}
junk = tags["junk"]
path = f"/api/projects/{pid}/tags/{junk['id']}"

print("--- удаление тега")
status, _ = call("DELETE", path, None, member)
check("участник без task.edit в проекте -> 403", status == 403, status)
status, _ = call("DELETE", path, None, stranger)
check("чужой человек -> 404", status == 404, status)
status, _ = call("DELETE", f"/api/projects/{pid}/tags/{uuid.uuid4()}", None, owner)
check("несуществующий тег -> 404", status == 404, status)

status, res = call("DELETE", path, None, owner)
check("владелец удаляет #junk -> 200, снят с 2 задач",
      status == 200 and res == {"deleted": "junk", "tasks_updated": 2}, (status, res))
left = [t["name"] for t in must(200, "GET", f"/api/projects/{pid}/tags", None, owner)]
check("#junk пропал из тегов проекта, #api остался", left == ["api"], left)
one = must(200, "GET", f"/api/tasks/{t1}", None, owner)
two = must(200, "GET", f"/api/tasks/{t2}", None, owner)
check("у задач тег снят, другие теги на месте", one["tags"] == ["api"] and two["tags"] == [], (one["tags"], two["tags"]))
status, _ = call("DELETE", path, None, owner)
check("повторное удаление -> 404", status == 404, status)

other = must(201, "POST", f"/api/projects/", {"name": "Other"}, owner)["id"]
api_id = must(200, "GET", f"/api/projects/{pid}/tags", None, owner)[0]["id"]
status, _ = call("DELETE", f"/api/projects/{other}/tags/{api_id}", None, owner)
check("тег другого проекта через чужой project_id -> 404", status == 404, status)

print()
if failures:
    sys.exit(f"Провалено: {len(failures)}")
print("Все проверки пройдены.")
