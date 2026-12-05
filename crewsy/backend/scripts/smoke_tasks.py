"""Быстрая проверка API задач и исполнителей "руками" — без curl и без кавычек в PowerShell.

Запуск (из корня проекта, где docker-compose.yml):
    docker compose exec backend python scripts/smoke_tasks.py

Скрипт сам регистрирует четырёх тестовых людей (случайные email), собирает проект
с группами, прогоняет сценарий и печатает PASS/FAIL по каждому шагу.
Тестовые пользователи остаются в БД — это нормально. Проект в конце скрипт удаляет сам.

Кто есть в сценарии:
  owner    — создатель проекта (Creator, все права)
  worker   — зашёл в группу «Backend» как её Member: в проекте прав нет,
             в группе только task.complete и comment.write
  viewer   — обычный Member проекта: может только смотреть
  stranger — не участник проекта вообще

Видимость (шаг 9): сначала проверяем, что без task.view_all человек видит только свои задачи
(где он исполнитель/автор), потом выдаём роли проекта «Member» право task.view_all — и дальше
viewer и worker видят все задачи проекта, как в старом сценарии.
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime

BASE = os.getenv("API_URL", "http://localhost:5000")
failures = []


def call(method, path, body=None, token=None):
    """Возвращает (http_статус, json_или_None)."""
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    path = urllib.parse.quote(path, safe="/?&=%,:+-_.~")   # русские буквы в ?q=...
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
    return data["token"], data["user"]["id"]


def must(status_expected, method, path, body=None, token=None):
    status, data = call(method, path, body, token)
    if status != status_expected:
        sys.exit(f"Подготовка сценария сломалась: {method} {path} -> {status}, ждали {status_expected}: {data}")
    return data


def titles(page):
    return sorted(t["title"] for t in page["items"])


def same_moment(iso_value, expected_iso):
    """Сравнивает моменты времени, а не строки: сервер может отдать +01:00 вместо Z."""
    return datetime.fromisoformat(iso_value) == datetime.fromisoformat(expected_iso)


owner, owner_id = register("owner")
worker, worker_id = register("worker")
viewer, viewer_id = register("viewer")
stranger, stranger_id = register("stranger")

# --- подготовка: проект, две группы, два участника
project = must(201, "POST", "/api/projects/", {"name": "Tasks smoke"}, owner)
pid = project["id"]
backend = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)
design = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Design"}, owner)
gb, gd = backend["id"], design["id"]

invite = must(201, "POST", f"/api/groups/{gb}/invites", None, owner)
must(200, "POST", f"/api/groups/invites/{invite['token']}/accept", None, worker)
invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, viewer)

other_project = must(201, "POST", "/api/projects/", {"name": "Other"}, owner)
foreign_group = must(201, "POST", "/api/groups/", {"project_id": other_project["id"], "name": "Foreign"}, owner)

print("--- создание задач")
status, t1 = call("POST", f"/api/projects/{pid}/tasks", {"title": "  Задача проекта  "}, owner)
check("создать задачу без группы -> 201", status == 201, t1)
check("название обрезано, значения по умолчанию",
      status == 201 and t1["title"] == "Задача проекта" and t1["status"] == "todo"
      and t1["priority"] == "medium" and t1["group_id"] is None
      and t1["assignees"] == [] and t1["completed_at"] is None and t1["created_by"] == owner_id, t1)

status, t2 = call("POST", f"/api/projects/{pid}/tasks", {
    "title": "Сделать логин", "description": "JWT", "group_id": gb, "priority": "high",
    "due_at": "2026-12-01T12:00:00Z", "assignee_ids": [worker_id, worker_id]}, owner)
check("создать задачу в группе с исполнителем и сроком -> 201", status == 201, t2)
check("исполнитель один (дубли убраны)",
      status == 201 and [a["user_id"] for a in t2["assignees"]] == [worker_id], t2)
check("group_id и priority сохранились", status == 201 and t2["group_id"] == gb and t2["priority"] == "high", t2)
check("due_at сохранился", status == 201 and same_moment(t2["due_at"], "2026-12-01T12:00:00+00:00"), t2)

status, t3 = call("POST", f"/api/projects/{pid}/tasks", {
    "title": "Нарисовать макет", "group_id": gd, "priority": "low"}, owner)
check("создать задачу в другой группе -> 201", status == 201, t3)
status, t4 = call("POST", f"/api/projects/{pid}/tasks", {
    "title": "Срочно починить БД", "description": "100% срочно_", "priority": "critical"}, owner)
check("создать critical-задачу -> 201", status == 201, t4)

print("--- проверка тела запроса и доступа к созданию")
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "   "}, owner)
check("пустое название -> 400", status == 400)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {}, owner)
check("нет названия -> 400", status == 400)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x", "priority": "urgent"}, owner)
check("неизвестный приоритет -> 400", status == 400)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x", "due_at": "вчера"}, owner)
check("кривая дата -> 400", status == 400)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x", "assignee_ids": [stranger_id]}, owner)
check("исполнитель не из проекта -> 400", status == 400)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x", "group_id": foreign_group["id"]}, owner)
check("группа из чужого проекта -> 404", status == 404)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x"})
check("без токена -> 401", status == 401)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x"}, stranger)
check("чужой человек создаёт -> 404", status == 404)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x"}, viewer)
check("Member проекта без прав создаёт -> 403", status == 403)
status, _ = call("POST", f"/api/projects/{pid}/tasks", {"title": "x", "group_id": gb}, worker)
check("участник группы без task.create создаёт -> 403", status == 403)

print("--- видимость: без task.view_all видны только свои задачи")
status, _ = call("GET", f"/api/tasks/{t2['id']}", token=viewer)
check("viewer без task.view_all не видит чужую задачу -> 404", status == 404)
status, page = call("GET", f"/api/projects/{pid}/tasks", token=viewer)
check("viewer без task.view_all: список пуст", status == 200 and page["total"] == 0, page)
status, page = call("GET", f"/api/projects/{pid}/tasks", token=worker)
check("worker видит только задачу, где он исполнитель",
      status == 200 and [t["id"] for t in page["items"]] == [t2["id"]], page)
check("в списке у задачи есть my_permissions",
      status == 200 and sorted(page["items"][0]["my_permissions"]) == ["comment.write", "task.complete"], page)
status, got = call("GET", f"/api/tasks/{t2['id']}", token=worker)
check("my_permissions у worker = права группы",
      status == 200 and sorted(got["my_permissions"]) == ["comment.write", "task.complete"], got)
status, _ = call("GET", f"/api/tasks/{t3['id']}", token=worker)
check("worker не видит задачу другой группы -> 404", status == 404)

status, roles = call("GET", f"/api/projects/{pid}/roles", token=owner)
member_role = next(r for r in roles if r["name"] == "Member")
status, _ = call("PATCH", f"/api/projects/{pid}/roles/{member_role['id']}", {"permissions": ["task.view_all"]}, owner)
check("выдать роли проекта Member право task.view_all", status == 200)

print("--- просмотр одной задачи")
status, got = call("GET", f"/api/tasks/{t2['id']}", token=viewer)
check("участник проекта видит задачу -> 200", status == 200 and got["id"] == t2["id"], got)
check("my_permissions у viewer = только task.view_all", status == 200 and got["my_permissions"] == ["task.view_all"], got)
status, got = call("GET", f"/api/tasks/{t2['id']}", token=worker)
check("my_permissions у worker = права группы + task.view_all",
      status == 200 and sorted(got["my_permissions"]) == ["comment.write", "task.complete", "task.view_all"], got)
status, got = call("GET", f"/api/tasks/{t2['id']}", token=owner)
check("comments_count есть и равен 0", status == 200 and got["comments_count"] == 0, got)
status, _ = call("GET", f"/api/tasks/{t2['id']}", token=stranger)
check("чужой человек не видит задачу -> 404", status == 404)
status, _ = call("GET", f"/api/tasks/{uuid.uuid4()}", token=owner)
check("несуществующая задача -> 404", status == 404)

print("--- список, фильтры, поиск, сортировка")
status, page = call("GET", f"/api/projects/{pid}/tasks", token=viewer)
check("viewer видит список -> 200", status == 200 and page["total"] == 4, page)
check("в ответе items/page/limit/total",
      status == 200 and page["page"] == 1 and page["limit"] == 20 and len(page["items"]) == 4, page)
status, _ = call("GET", f"/api/projects/{pid}/tasks", token=stranger)
check("чужой человек -> 404", status == 404)

status, page = call("GET", f"/api/projects/{pid}/tasks?group_id=none", token=owner)
check("group_id=none — задачи без группы", titles(page) == sorted(["Срочно починить БД", "Задача проекта"]), page)
status, page = call("GET", f"/api/projects/{pid}/tasks?group_id={gb}", token=owner)
check("фильтр по группе", titles(page) == ["Сделать логин"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?priority=high,critical", token=owner)
check("несколько приоритетов через запятую", titles(page) == sorted(["Срочно починить БД", "Сделать логин"]), page)
status, page = call("GET", f"/api/projects/{pid}/tasks?assignee_id=me", token=worker)
check("assignee_id=me — мои задачи", titles(page) == ["Сделать логин"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?assignee_id={worker_id}", token=owner)
check("assignee_id=<uuid>", titles(page) == ["Сделать логин"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?assignee_id=me", token=viewer)
check("у viewer своих задач нет", status == 200 and page["total"] == 0, page)
status, page = call("GET", f"/api/projects/{pid}/tasks?q=ЛОГИН", token=owner)
check("поиск по названию без учёта регистра", titles(page) == ["Сделать логин"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?q=jwt", token=owner)
check("поиск по описанию", titles(page) == ["Сделать логин"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?q=100%25", token=owner)
check("% в поиске — обычный символ", titles(page) == ["Срочно починить БД"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?q=%25", token=owner)
check("одиночный % не находит всё подряд", status == 200 and page["total"] == 1, page)
status, page = call("GET", f"/api/projects/{pid}/tasks?due_before=2026-12-31", token=owner)
check("due_before", titles(page) == ["Сделать логин"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?due_after=2027-01-01", token=owner)
check("due_after — ничего", status == 200 and page["total"] == 0, page)

status, page = call("GET", f"/api/projects/{pid}/tasks?sort=-priority", token=owner)
check("sort=-priority: critical, high, medium, low",
      [t["priority"] for t in page["items"]] == ["critical", "high", "medium", "low"], page)
status, page = call("GET", f"/api/projects/{pid}/tasks?sort=priority", token=owner)
check("sort=priority: low первым", status == 200 and page["items"][0]["priority"] == "low", page)
status, page = call("GET", f"/api/projects/{pid}/tasks?sort=due_at", token=owner)
check("sort=due_at: задачи без срока в конце",
      status == 200 and page["items"][0]["title"] == "Сделать логин", page)
status, page = call("GET", f"/api/projects/{pid}/tasks?sort=created_at", token=owner)
check("sort=created_at: старые первыми", status == 200 and page["items"][0]["id"] == t1["id"], page)

status, page = call("GET", f"/api/projects/{pid}/tasks?limit=2&page=2&sort=created_at", token=owner)
check("пагинация: страница 2 по 2", status == 200 and len(page["items"]) == 2 and page["total"] == 4
      and page["page"] == 2 and page["limit"] == 2, page)
for bad in ["limit=1000", "limit=0", "page=0", "page=abc", "status=wat", "sort=title",
            "group_id=abc", "assignee_id=abc", "due_before=вчера"]:
    status, _ = call("GET", f"/api/projects/{pid}/tasks?{bad}", token=owner)
    check(f"плохой параметр ?{bad} -> 400", status == 400)

print("--- изменение задачи")
status, upd = call("PATCH", f"/api/tasks/{t1['id']}", {"title": "Новое имя", "priority": "high",
                                                       "description": "текст", "due_at": "2026-12-05T10:00:00+01:00"}, owner)
check("owner меняет поля", status == 200 and upd["title"] == "Новое имя" and upd["priority"] == "high"
      and upd["description"] == "текст" and same_moment(upd["due_at"], "2026-12-05T09:00:00+00:00"), upd)
status, upd = call("PATCH", f"/api/tasks/{t1['id']}", {"due_at": None, "description": None}, owner)
check("due_at и description можно обнулить", status == 200 and upd["due_at"] is None and upd["description"] is None, upd)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {}, owner)
check("пустой PATCH -> 400", status == 400)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {"title": "  "}, owner)
check("пустое название при правке -> 400", status == 400)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {"priority": "urgent"}, owner)
check("плохой приоритет при правке -> 400", status == 400)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {"title": "hack"}, viewer)
check("viewer правит -> 403", status == 403)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {"title": "hack"}, stranger)
check("чужой правит -> 404", status == 404)
status, _ = call("PATCH", f"/api/tasks/{t2['id']}", {"title": "hack"}, worker)
check("worker (только task.complete) меняет название -> 403", status == 403)
status, _ = call("PATCH", f"/api/tasks/{t2['id']}", {"status": "in_progress", "title": "hack"}, worker)
check("worker меняет статус вместе с названием -> 403", status == 403)
status, upd = call("PATCH", f"/api/tasks/{t2['id']}", {"status": "in_progress"}, worker)
check("worker меняет только статус задачи своей группы -> 200", status == 200 and upd["status"] == "in_progress", upd)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {"status": "in_progress"}, worker)
check("worker меняет статус задачи без группы -> 403", status == 403)
status, _ = call("PATCH", f"/api/tasks/{t3['id']}", {"status": "in_progress"}, worker)
check("worker меняет статус задачи чужой группы -> 403", status == 403)

print("--- смена статуса (drag & drop)")
status, st = call("PATCH", f"/api/tasks/{t2['id']}/status", {"status": "done"}, worker)
check("в done -> completed_at проставлен",
      status == 200 and st["status"] == "done" and st["completed_at"] is not None, st)
first_completed = st["completed_at"] if status == 200 else None
status, st = call("PATCH", f"/api/tasks/{t2['id']}/status", {"status": "done"}, owner)
check("повторный done не сдвигает completed_at", status == 200 and st["completed_at"] == first_completed, st)
status, st = call("PATCH", f"/api/tasks/{t2['id']}/status", {"status": "todo"}, owner)
check("из done -> completed_at = null", status == 200 and st["status"] == "todo" and st["completed_at"] is None, st)
status, _ = call("PATCH", f"/api/tasks/{t2['id']}/status", {"status": "archived"}, owner)
check("неизвестный статус -> 400", status == 400)
status, _ = call("PATCH", f"/api/tasks/{t2['id']}/status", {}, owner)
check("нет статуса -> 400", status == 400)
status, _ = call("PATCH", f"/api/tasks/{t2['id']}/status", {"status": "done"}, viewer)
check("viewer меняет статус -> 403", status == 403)
status, _ = call("PATCH", f"/api/tasks/{t2['id']}/status", {"status": "done"}, stranger)
check("чужой меняет статус -> 404", status == 404)
status, page = call("GET", f"/api/projects/{pid}/tasks?status=in_progress,done", token=owner)
check("фильтр по статусу", status == 200 and page["total"] == 0, page)
call("PATCH", f"/api/tasks/{t4['id']}", {"status": "done"}, owner)
status, got = call("GET", f"/api/tasks/{t4['id']}", token=owner)
check("PATCH со status тоже ставит completed_at", status == 200 and got["completed_at"] is not None, got)

print("--- перенос между группами")
status, upd = call("PATCH", f"/api/tasks/{t1['id']}", {"group_id": gd}, owner)
check("перенести задачу в группу", status == 200 and upd["group_id"] == gd, upd)
status, upd = call("PATCH", f"/api/tasks/{t1['id']}", {"group_id": None}, owner)
check("вернуть задачу в проект (group_id = null)", status == 200 and upd["group_id"] is None, upd)
status, _ = call("PATCH", f"/api/tasks/{t1['id']}", {"group_id": foreign_group["id"]}, owner)
check("перенести в группу чужого проекта -> 404", status == 404)

print("--- исполнители")
status, a = call("POST", f"/api/tasks/{t3['id']}/assignees", {"user_id": viewer_id}, owner)
check("назначить исполнителя -> 201", status == 201 and a["user_id"] == viewer_id and a["task_id"] == t3["id"], a)
status, _ = call("POST", f"/api/tasks/{t3['id']}/assignees", {"user_id": viewer_id}, owner)
check("повторное назначение -> 409", status == 409)
status, _ = call("POST", f"/api/tasks/{t3['id']}/assignees", {"user_id": stranger_id}, owner)
check("назначить не участника проекта -> 400", status == 400)
status, _ = call("POST", f"/api/tasks/{t3['id']}/assignees", {}, owner)
check("нет user_id -> 400", status == 400)
status, _ = call("POST", f"/api/tasks/{t3['id']}/assignees", {"user_id": worker_id}, worker)
check("worker без task.assign назначает -> 403", status == 403)
status, _ = call("POST", f"/api/tasks/{t3['id']}/assignees", {"user_id": worker_id}, stranger)
check("чужой назначает -> 404", status == 404)
status, got = call("GET", f"/api/tasks/{t3['id']}", token=owner)
check("исполнитель виден в задаче",
      status == 200 and [x["user_id"] for x in got["assignees"]] == [viewer_id], got)
status, _ = call("DELETE", f"/api/tasks/{t3['id']}/assignees/{viewer_id}", token=worker)
check("worker снимает исполнителя -> 403", status == 403)
status, _ = call("DELETE", f"/api/tasks/{t3['id']}/assignees/{viewer_id}", token=owner)
check("снять исполнителя", status == 200)
status, _ = call("DELETE", f"/api/tasks/{t3['id']}/assignees/{viewer_id}", token=owner)
check("снять ещё раз -> 404", status == 404)

print("--- удаление")
status, _ = call("DELETE", f"/api/tasks/{t2['id']}", token=viewer)
check("viewer удаляет -> 403", status == 403)
status, _ = call("DELETE", f"/api/tasks/{t2['id']}", token=worker)
check("worker удаляет -> 403", status == 403)
status, _ = call("DELETE", f"/api/tasks/{t2['id']}", token=stranger)
check("чужой удаляет -> 404", status == 404)
status, _ = call("DELETE", f"/api/tasks/{t2['id']}", token=owner)
check("owner удаляет задачу с исполнителем", status == 200)
status, _ = call("GET", f"/api/tasks/{t2['id']}", token=owner)
check("после удаления -> 404", status == 404)

print("--- связь с группами и проектами")
status, _ = call("DELETE", f"/api/groups/{gd}", token=owner)
check("удалить группу", status == 200)
status, _ = call("GET", f"/api/tasks/{t3['id']}", token=owner)
check("задача удалённой группы удалена вместе с ней -> 404", status == 404)
status, _ = call("DELETE", f"/api/projects/{pid}/members/{worker_id}", token=owner)
check("исключить worker из проекта", status == 200)
status, _ = call("GET", f"/api/tasks/{t1['id']}", token=worker)
check("исключённый больше не видит задачи -> 404", status == 404)
status, _ = call("DELETE", f"/api/projects/{pid}", token=owner)
check("удалить проект вместе с задачами", status == 200)
status, _ = call("DELETE", f"/api/projects/{other_project['id']}", token=owner)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
