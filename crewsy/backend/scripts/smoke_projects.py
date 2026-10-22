"""Быстрая проверка API проектов "руками" — без curl и без кавычек в PowerShell.

Запуск (из корня проекта, где docker-compose.yml):
    docker compose exec backend python scripts/smoke_projects.py

Скрипт сам регистрирует двух тестовых пользователей (случайные email),
прогоняет сценарий и печатает PASS/FAIL по каждому шагу.
Тестовые данные остаются в БД (пользователи) — это нормально.
Проект в конце скрипт удаляет сам.
"""
import json
import os
import sys
import urllib.error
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
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            raw, status = resp.read(), resp.status
    except urllib.error.HTTPError as err:
        raw, status = err.read(), err.code
    return status, (json.loads(raw) if raw else None)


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
    return data["token"]


owner = register("owner")
stranger = register("stranger")

# --- проекты
status, project = call("POST", "/api/projects/", {"name": "Smoke test"}, owner)
check("создать проект -> 201", status == 201, project)
pid = project["id"]

status, projects = call("GET", "/api/projects/", token=owner)
check("проект есть в моём списке", status == 200 and any(p["id"] == pid for p in projects), projects)

status, detail = call("GET", f"/api/projects/{pid}", token=owner)
check("детали: я Creator и владелец",
      status == 200 and detail["my_role"] == "Creator" and detail["is_owner"], detail)
check("детали: один участник", status == 200 and len(detail["members"]) == 1, detail)

status, _ = call("PATCH", f"/api/projects/{pid}", {"name": "Smoke test 2"}, owner)
check("переименовать проект", status == 200)

# --- доступ
status, _ = call("GET", "/api/projects/")
check("без токена -> 401", status == 401)
status, _ = call("GET", f"/api/projects/{pid}", token=stranger)
check("чужой человек не видит проект -> 404", status == 404)
status, _ = call("POST", "/api/projects/", {"name": "   "}, owner)
check("пустое имя -> 400", status == 400)

# --- роли
status, roles = call("GET", f"/api/projects/{pid}/roles", token=owner)
names = sorted(r["name"] for r in roles) if status == 200 else []
check("по умолчанию роли Admin/Creator/Member", names == ["Admin", "Creator", "Member"], roles)
creator_role = next(r for r in roles if r["name"] == "Creator")

status, role = call("POST", f"/api/projects/{pid}/roles",
                    {"name": "Главный разработчик", "permissions": ["task.create", "task.edit"]}, owner)
check("создать свою роль -> 201", status == 201, role)
status, _ = call("POST", f"/api/projects/{pid}/roles", {"name": "главный РАЗРАБОТЧИК"}, owner)
check("роль с тем же именем -> 409", status == 409)
status, _ = call("POST", f"/api/projects/{pid}/roles", {"name": "X", "permissions": ["god.mode"]}, owner)
check("несуществующее право -> 400", status == 400)
status, updated = call("PATCH", f"/api/projects/{pid}/roles/{role['id']}", {"name": "Помощник"}, owner)
check("переименовать роль", status == 200 and updated["name"] == "Помощник", updated)
status, _ = call("DELETE", f"/api/projects/{pid}/roles/{creator_role['id']}", token=owner)
check("роль Creator удалить нельзя -> 403", status == 403)
status, _ = call("DELETE", f"/api/projects/{pid}/roles/{role['id']}", token=owner)
check("удалить свою роль", status == 200)

# --- участники
status, _ = call("DELETE", f"/api/projects/{pid}/members/{detail['owner_id']}", token=owner)
check("создателя исключить нельзя -> 403", status == 403)

# --- удаление
status, _ = call("DELETE", f"/api/projects/{pid}", token=owner)
check("удалить проект", status == 200)
status, _ = call("GET", f"/api/projects/{pid}", token=owner)
check("после удаления -> 404", status == 404)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
