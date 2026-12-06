"""Быстрая проверка API групп "руками" - без curl и без кавычек в PowerShell.

Запуск (из корня проекта, где docker-compose.yml):
    docker compose exec backend python scripts/smoke_groups.py

Скрипт регистрирует двух тестовых пользователей (случайные email), создаёт
проект и группы, прогоняет сценарий и печатает PASS/FAIL по каждому шагу.
Группы и проект в конце скрипт удаляет сам.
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
stranger = register("stranger")

# --- подготовка: проект
status, project = call("POST", "/api/projects/", {"name": "Groups smoke"}, owner)
check("создать проект -> 201", status == 201, project)
pid = project["id"]
status, pdetail = call("GET", f"/api/projects/{pid}", token=owner)
owner_id = pdetail["owner_id"]

# --- создание группы
status, group = call("POST", "/api/groups/", {"project_id": pid, "name": "Backend team"}, owner)
check("создать группу -> 201", status == 201 and group["name"] == "Backend team"
      and group["project_id"] == pid, group)
gid = group["id"]

status, group2 = call("POST", "/api/groups/", {"project_id": pid, "name": "Design team"}, owner)
check("создать вторую группу -> 201", status == 201, group2)
gid2 = group2["id"]

status, _ = call("POST", "/api/groups/", {"project_id": pid, "name": "BACKEND TEAM"}, owner)
check("группа с тем же именем (другой регистр) -> 409", status == 409)
status, _ = call("POST", "/api/groups/", {"project_id": pid, "name": "   "}, owner)
check("пустое имя группы -> 400", status == 400)
status, _ = call("POST", "/api/groups/", {"name": "Без проекта"}, owner)
check("нет project_id -> 400", status == 400)
status, _ = call("POST", "/api/groups/", {"project_id": pid, "name": "No token"})
check("создать группу без токена -> 401", status == 401)

# --- список и просмотр
status, groups = call("GET", f"/api/groups/project/{pid}", token=owner)
ids = [g["id"] for g in groups] if status == 200 else []
check("обе группы есть в списке проекта", gid in ids and gid2 in ids, groups)

status, detail = call("GET", f"/api/groups/{gid}", token=owner)
check("детали: один участник - я, роль Admin",
      status == 200 and len(detail["members"]) == 1
      and detail["members"][0]["user_id"] == owner_id
      and detail["members"][0]["role_name"] == "Admin", detail)
check("детали: мои права содержат role.manage и member.manage",
      status == 200 and {"role.manage", "member.manage"} <= set(detail["my_permissions"]), detail)

# --- чужой человек (не участник проекта) ничего не видит и не меняет
status, _ = call("GET", f"/api/groups/{gid}", token=stranger)
check("чужой не видит группу -> 404", status == 404)
status, _ = call("GET", f"/api/groups/project/{pid}", token=stranger)
check("чужой не видит список групп проекта -> 404", status == 404)
status, _ = call("POST", "/api/groups/", {"project_id": pid, "name": "Hack"}, stranger)
check("чужой не может создать группу -> 404", status == 404)
status, _ = call("PATCH", f"/api/groups/{gid}", {"name": "Hacked"}, stranger)
check("чужой не может переименовать -> 404", status == 404)
status, _ = call("DELETE", f"/api/groups/{gid}", token=stranger)
check("чужой не может удалить -> 404", status == 404)
status, _ = call("GET", f"/api/groups/{gid}/roles", token=stranger)
check("чужой не видит роли группы -> 404", status == 404)

# --- переименование группы
status, renamed = call("PATCH", f"/api/groups/{gid}", {"name": "Backend crew"}, owner)
check("переименовать группу", status == 200 and renamed["name"] == "Backend crew", renamed)
status, _ = call("PATCH", f"/api/groups/{gid}", {"name": "design TEAM"}, owner)
check("переименовать в имя другой группы -> 409", status == 409)
status, _ = call("PATCH", f"/api/groups/{gid}", {"name": "BACKEND CREW"}, owner)
check("сменить регистр своего же имени -> 200", status == 200)
status, _ = call("PATCH", f"/api/groups/{gid}", {"name": "   "}, owner)
check("переименовать в пустое имя -> 400", status == 400)

# --- роли группы
status, roles = call("GET", f"/api/groups/{gid}/roles", token=owner)
names = sorted(r["name"] for r in roles) if status == 200 else []
check("по умолчанию роли Admin/Member", names == ["Admin", "Member"], roles)
admin_role = next(r for r in roles if r["name"] == "Admin")
member_role = next(r for r in roles if r["name"] == "Member")

status, role = call("POST", f"/api/groups/{gid}/roles",
                    {"name": "Тестировщик", "permissions": ["task.edit", "task.create", "task.edit"]}, owner)
check("создать свою роль -> 201, права без дублей и по порядку",
      status == 201 and role["permissions"] == ["task.create", "task.edit"], role)
status, _ = call("POST", f"/api/groups/{gid}/roles", {"name": "тестировщик"}, owner)
check("роль с тем же именем -> 409", status == 409)
status, _ = call("POST", f"/api/groups/{gid}/roles", {"name": "admin"}, owner)
check("роль с именем Admin (другой регистр) -> 409", status == 409)
status, _ = call("POST", f"/api/groups/{gid}/roles", {"name": "X", "permissions": ["god.mode"]}, owner)
check("несуществующее право -> 400", status == 400)
status, _ = call("POST", f"/api/groups/{gid}/roles", {"name": "Y", "permissions": ["project.edit"]}, owner)
check("право уровня проекта в группе -> 400", status == 400)

status, upd = call("PATCH", f"/api/groups/{gid}/roles/{role['id']}", {"name": "QA"}, owner)
check("переименовать роль", status == 200 and upd["name"] == "QA", upd)
status, upd = call("PATCH", f"/api/groups/{gid}/roles/{role['id']}", {"permissions": ["comment.write"]}, owner)
check("изменить только права роли (имя не трогаем)",
      status == 200 and upd["name"] == "QA" and upd["permissions"] == ["comment.write"], upd)
status, _ = call("PATCH", f"/api/groups/{gid}/roles/{role['id']}", {"name": "Member"}, owner)
check("переименовать роль в занятое имя -> 409", status == 409)
status, _ = call("PATCH", f"/api/groups/{gid}/roles/{role['id']}", {"permissions": ["god.mode"]}, owner)
check("PATCH роли с несуществующим правом -> 400", status == 400)
status, _ = call("PATCH", f"/api/groups/{gid}/roles/{uuid.uuid4()}", {"name": "Z"}, owner)
check("PATCH несуществующей роли -> 404", status == 404)

status, _ = call("DELETE", f"/api/groups/{gid}/roles/{admin_role['id']}", token=owner)
check("удалить роль, которая назначена участнику -> 409", status == 409)
status, _ = call("DELETE", f"/api/groups/{gid}/roles/{role['id']}", token=owner)
check("удалить свою роль без участников", status == 200)
status, _ = call("DELETE", f"/api/groups/{gid}/roles/{role['id']}", token=owner)
check("удалить роль повторно -> 404", status == 404)

# --- участники группы
status, other_roles = call("GET", f"/api/groups/{gid2}/roles", token=owner)
foreign_role = other_roles[0] if status == 200 else {"id": str(uuid.uuid4())}

# второй участник: вступает в проект по ссылке, владелец добавляет его в группу
mate = register("mate")
status, invite = call("POST", f"/api/projects/{pid}/invites", {}, owner)
call("POST", f"/api/projects/invites/{invite['token']}/accept", token=mate)
_, mate_me = call("GET", "/api/auth/me", token=mate)
mate_id = mate_me["id"]
status, _ = call("POST", f"/api/groups/{gid}/members", {"user_id": mate_id}, owner)
check("добавить участника проекта в группу -> 201", status == 201)

status, _ = call("PATCH", f"/api/groups/{gid}/members/{owner_id}", {"role_id": member_role["id"]}, owner)
check("сменить СВОЮ роль нельзя -> 403", status == 403)
status, changed = call("PATCH", f"/api/groups/{gid}/members/{mate_id}", {"role_id": admin_role["id"]}, owner)
check("сменить роль другому участнику -> Admin",
      status == 200 and changed["role_name"] == "Admin", changed)
status, _ = call("PATCH", f"/api/groups/{gid}/members/{owner_id}", {"role_id": member_role["id"]}, mate)
check("админ группы не может менять роль владельцу проекта -> 403", status == 403)
status, _ = call("DELETE", f"/api/groups/{gid}/members/{owner_id}", token=mate)
check("админ группы не может исключить владельца проекта -> 403", status == 403)
status, changed = call("PATCH", f"/api/groups/{gid}/members/{mate_id}", {"role_id": member_role["id"]}, owner)
check("вернуть участнику роль Member", status == 200 and changed["role_name"] == "Member", changed)
status, _ = call("PATCH", f"/api/groups/{gid}/members/{mate_id}", {"role_id": foreign_role["id"]}, owner)
check("роль из другой группы -> 404", status == 404)
status, _ = call("PATCH", f"/api/groups/{gid}/members/{mate_id}", {"role_id": str(uuid.uuid4())}, owner)
check("несуществующая роль -> 404", status == 404)
status, _ = call("PATCH", f"/api/groups/{gid}/members/{mate_id}", {}, owner)
check("нет role_id -> 400", status == 400)
status, _ = call("PATCH", f"/api/groups/{gid}/members/{uuid.uuid4()}", {"role_id": member_role["id"]}, owner)
check("сменить роль несуществующему участнику -> 404", status == 404)
status, _ = call("DELETE", f"/api/groups/{gid}/members/{uuid.uuid4()}", token=owner)
check("исключить несуществующего участника -> 404", status == 404)

status, _ = call("DELETE", f"/api/groups/{gid}/members/{owner_id}", token=owner)
check("выйти из группы самому -> 200", status == 200)
status, detail = call("GET", f"/api/groups/{gid}", token=owner)
check("в группе остался только второй участник (а я всё ещё вижу группу как участник проекта)",
      status == 200 and [m["user_id"] for m in detail["members"]] == [mate_id], detail)

# --- удаление
status, _ = call("DELETE", f"/api/groups/{gid}", token=owner)
check("удалить группу", status == 200)
status, _ = call("GET", f"/api/groups/{gid}", token=owner)
check("после удаления группа -> 404", status == 404)
status, groups = call("GET", f"/api/groups/project/{pid}", token=owner)
check("в списке осталась только вторая группа",
      status == 200 and [g["id"] for g in groups] == [gid2], groups)

# --- уборка
call("DELETE", f"/api/groups/{gid2}", token=owner)
call("DELETE", f"/api/projects/{pid}", token=owner)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")