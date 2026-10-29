"""Быстрая проверка приглашений по ссылке — без curl и без кавычек в PowerShell.

Запуск (из корня проекта, где docker-compose.yml):
    docker compose exec backend python scripts/smoke_invites.py

Скрипт регистрирует нескольких тестовых пользователей, создаёт проект и группу,
приглашает людей по ссылкам и печатает PASS/FAIL по каждому шагу.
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
    """Возвращает (http_статус, json_или_текст_или_None)."""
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
    if not raw:
        return status, None
    try:
        return status, json.loads(raw)
    except ValueError:
        return status, raw.decode(errors="replace")[:300]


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
guest = register("guest")       # зайдёт по приглашению в проект
newbie = register("newbie")     # зайдёт по приглашению в группу (в проекте его ещё нет)
late = register("late")         # опоздает: ссылка уже будет использована

# --- подготовка
_, project = call("POST", "/api/projects/", {"name": "Invites smoke"}, owner)
pid = project["id"]
_, group = call("POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)
gid = group["id"]

# --- приглашение в проект
status, invite = call("POST", f"/api/projects/{pid}/invites", token=owner)
check("создать приглашение в проект -> 201, роль Member, токен выдан",
      status == 201 and invite["role_name"] == "Member" and len(invite.get("token", "")) > 20, invite)
token = invite["token"]

status, _ = call("POST", f"/api/projects/{pid}/invites", token=guest)
check("чужой (не участник) не может приглашать -> 404", status == 404)

status, preview = call("GET", f"/api/projects/invites/{token}", token=guest)
check("превью: проект и роль видны, ещё не участник",
      status == 200 and preview["project_name"] == "Invites smoke"
      and preview["role_name"] == "Member" and preview["already_member"] is False, preview)

status, joined = call("POST", f"/api/projects/invites/{token}/accept", token=guest)
check("принять приглашение -> 200", status == 200 and joined["role_name"] == "Member", joined)

status, detail = call("GET", f"/api/projects/{pid}", token=guest)
check("теперь проект виден; по умолчанию только просмотр (прав нет)",
      status == 200 and detail["my_permissions"] == [], detail)

status, _ = call("POST", f"/api/projects/invites/{token}/accept", token=late)
check("повторно по той же ссылке -> 400 (одноразовая)", status == 400)

status, _ = call("POST", f"/api/projects/{pid}/invites", token=guest)
check("участник без права invite.create не может приглашать -> 403", status == 403)

# --- список и отзыв
_, second = call("POST", f"/api/projects/{pid}/invites", token=owner)
status, active = call("GET", f"/api/projects/{pid}/invites", token=owner)
check("в списке только действующие приглашения и без токенов",
      status == 200 and len(active) == 1 and "token" not in active[0], active)
status, _ = call("DELETE", f"/api/projects/{pid}/invites/{second['id']}", token=owner)
check("отозвать приглашение -> 200", status == 200)
status, _ = call("POST", f"/api/projects/invites/{second['token']}/accept", token=late)
check("отозванная ссылка не работает -> 404", status == 404)

# --- роли в приглашении
_, roles = call("GET", f"/api/projects/{pid}/roles", token=owner)
creator = next(r for r in roles if r["name"] == "Creator")
admin = next(r for r in roles if r["name"] == "Admin")
status, _ = call("POST", f"/api/projects/{pid}/invites", {"role_id": creator["id"]}, owner)
check("пригласить с ролью Creator нельзя -> 403", status == 403)
status, admin_invite = call("POST", f"/api/projects/{pid}/invites", {"role_id": admin["id"]}, owner)
check("пригласить с ролью Admin -> 201", status == 201 and admin_invite["role_name"] == "Admin", admin_invite)

# --- уже участник: ссылка не сгорает
status, _ = call("POST", f"/api/projects/invites/{admin_invite['token']}/accept", token=guest)
check("уже участник -> 409", status == 409)
status, _ = call("POST", f"/api/projects/invites/{admin_invite['token']}/accept", token=late)
check("ссылка не сгорела от 409 — другой человек её принимает", status == 200)

# --- приглашение в группу (человека ещё нет в проекте)
status, ginvite = call("POST", f"/api/groups/{gid}/invites", token=owner)
check("создать приглашение в группу -> 201, роль Member", status == 201 and ginvite["role_name"] == "Member", ginvite)
status, gpreview = call("GET", f"/api/groups/invites/{ginvite['token']}", token=newbie)
check("превью группы: человек будет добавлен и в проект",
      status == 200 and gpreview["group_name"] == "Backend" and gpreview["will_join_project"] is True, gpreview)
status, gjoined = call("POST", f"/api/groups/invites/{ginvite['token']}/accept", token=newbie)
check("принять приглашение в группу -> 200, добавлен и в проект",
      status == 200 and gjoined["joined_project"] is True, gjoined)
status, pdetail = call("GET", f"/api/projects/{pid}", token=newbie)
check("в проекте он только смотрит", status == 200 and pdetail["my_permissions"] == [], pdetail)
status, gdetail = call("GET", f"/api/groups/{gid}", token=newbie)
check("в своей группе может отмечать задачи и комментировать, но не управлять",
      status == 200 and set(gdetail["my_permissions"]) == {"task.complete", "comment.write"}, gdetail)
status, _ = call("POST", f"/api/groups/invites/{ginvite['token']}/accept", token=late)
check("повторно по ссылке группы -> 400", status == 400)

status, _ = call("GET", "/api/projects/invites/no-such-token", token=owner)
check("несуществующий токен -> 404", status == 404)
status, _ = call("GET", f"/api/projects/invites/{token}")
check("без токена авторизации -> 401", status == 401)

# --- уборка
call("DELETE", f"/api/projects/{pid}", token=owner)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
