"""Быстрая проверка API комментариев "руками" — без curl и без кавычек в PowerShell.

Запуск (из корня проекта, где docker-compose.yml):
    docker compose exec backend python scripts/smoke_comments.py

Скрипт сам регистрирует тестовых людей (случайные email), собирает проект с задачами,
прогоняет сценарий и печатает PASS/FAIL по каждому шагу.
Тестовые пользователи остаются в БД — это нормально. Проект в конце скрипт удаляет сам.

Кто есть в сценарии:
  owner    — создатель проекта (Creator, все права)
  worker   — участник группы «Backend»: право писать комментарии есть ТОЛЬКО в задачах этой группы
  viewer   — обычный Member проекта: может только смотреть, писать нельзя
  stranger — не участник проекта вообще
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


owner, owner_id, owner_name = register("owner")
worker, worker_id, worker_name = register("worker")
viewer, viewer_id, _ = register("viewer")
stranger, stranger_id, _ = register("stranger")

# --- подготовка: проект, группа Backend, две задачи
project = must(201, "POST", "/api/projects/", {"name": "Comments smoke"}, owner)
pid = project["id"]
group = must(201, "POST", "/api/groups/", {"project_id": pid, "name": "Backend"}, owner)
invite = must(201, "POST", f"/api/groups/{group['id']}/invites", None, owner)
must(200, "POST", f"/api/groups/invites/{invite['token']}/accept", None, worker)
invite = must(201, "POST", f"/api/projects/{pid}/invites", None, owner)
must(200, "POST", f"/api/projects/invites/{invite['token']}/accept", None, viewer)
# Шаг 9: задачи видны только с правом task.view_all — даём его роли проекта «Member»,
# чтобы viewer и worker видели все задачи (проверяем здесь права на комментарии, а не видимость).
member_role = next(r for r in must(200, "GET", f"/api/projects/{pid}/roles", None, owner) if r["name"] == "Member")
must(200, "PATCH", f"/api/projects/{pid}/roles/{member_role['id']}", {"permissions": ["task.view_all"]}, owner)

group_task = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Задача группы", "group_id": group["id"]}, owner)
plain_task = must(201, "POST", f"/api/projects/{pid}/tasks", {"title": "Задача проекта"}, owner)
gt, pt = group_task["id"], plain_task["id"]

print("--- создание комментария")
status, c1 = call("POST", f"/api/tasks/{gt}/comments", {"content": "  Первый  "}, owner)
check("owner пишет комментарий -> 201", status == 201, c1)
check("в ответе id, task_id, user, content, created_at",
      status == 201 and c1["task_id"] == gt and c1["content"] == "Первый"
      and c1["user"] == {"id": owner_id, "username": owner_name} and c1["created_at"], c1)
status, c2 = call("POST", f"/api/tasks/{gt}/comments", {"content": "Второй"}, worker)
check("worker пишет в задачу своей группы -> 201", status == 201, c2)
status, c3 = call("POST", f"/api/tasks/{gt}/comments", {"content": "Третий"}, owner)
check("третий комментарий -> 201", status == 201, c3)
status, c4 = call("POST", f"/api/tasks/{pt}/comments", {"content": "В задаче проекта"}, owner)
check("owner пишет в задачу без группы -> 201", status == 201, c4)

print("--- проверка тела запроса и прав")
status, _ = call("POST", f"/api/tasks/{gt}/comments", {"content": "   "}, owner)
check("пустой текст (одни пробелы) -> 400", status == 400)
status, _ = call("POST", f"/api/tasks/{gt}/comments", {}, owner)
check("нет текста -> 400", status == 400)
status, _ = call("POST", f"/api/tasks/{gt}/comments", {"content": "а" * 5001}, owner)
check("слишком длинный текст -> 400", status == 400)
status, _ = call("POST", f"/api/tasks/{gt}/comments", {"content": "привет"})
check("без токена -> 401", status == 401)
status, _ = call("POST", f"/api/tasks/{gt}/comments", {"content": "привет"}, stranger)
check("чужой человек пишет -> 404", status == 404)
status, _ = call("POST", f"/api/tasks/{gt}/comments", {"content": "привет"}, viewer)
check("viewer без comment.write пишет -> 403", status == 403)
status, _ = call("POST", f"/api/tasks/{pt}/comments", {"content": "привет"}, worker)
check("worker пишет в задачу без группы (права только в группе) -> 403", status == 403)
status, _ = call("POST", f"/api/tasks/{uuid.uuid4()}/comments", {"content": "привет"}, owner)
check("несуществующая задача -> 404", status == 404)

print("--- список комментариев")
status, page = call("GET", f"/api/tasks/{gt}/comments", token=viewer)
check("viewer видит комментарии -> 200", status == 200 and page["total"] == 3, page)
check("порядок: от старых к новым",
      status == 200 and [c["content"] for c in page["items"]] == ["Первый", "Второй", "Третий"], page)
check("в ответе page и limit", status == 200 and page["page"] == 1 and page["limit"] == 20, page)
status, page = call("GET", f"/api/tasks/{pt}/comments", token=owner)
check("комментарии другой задачи не смешиваются",
      status == 200 and [c["content"] for c in page["items"]] == ["В задаче проекта"], page)
status, page = call("GET", f"/api/tasks/{gt}/comments?limit=2&page=2", token=owner)
check("пагинация: страница 2 по 2 -> один комментарий",
      status == 200 and [c["content"] for c in page["items"]] == ["Третий"] and page["total"] == 3, page)
for bad in ["limit=0", "limit=1000", "page=0", "page=abc"]:
    status, _ = call("GET", f"/api/tasks/{gt}/comments?{bad}", token=owner)
    check(f"плохой параметр ?{bad} -> 400", status == 400)
status, _ = call("GET", f"/api/tasks/{gt}/comments")
check("список без токена -> 401", status == 401)
status, _ = call("GET", f"/api/tasks/{gt}/comments", token=stranger)
check("чужой человек не видит комментарии -> 404", status == 404)

print("--- счётчик комментариев в задаче")
status, got = call("GET", f"/api/tasks/{gt}", token=owner)
check("в задаче comments_count = 3", status == 200 and got["comments_count"] == 3, got)
status, page = call("GET", f"/api/projects/{pid}/tasks?group_id={group['id']}", token=owner)
check("в списке задач comments_count = 3", status == 200 and page["items"][0]["comments_count"] == 3, page)

print("--- удаление комментария")
status, _ = call("DELETE", f"/api/comments/{c2.get('id')}", token=viewer)
check("viewer удаляет чужой комментарий -> 403", status == 403)
status, _ = call("DELETE", f"/api/comments/{c1.get('id')}", token=worker)
check("worker удаляет комментарий владельца -> 403", status == 403)
status, _ = call("DELETE", f"/api/comments/{c2.get('id')}", token=stranger)
check("чужой человек удаляет -> 404", status == 404)
status, _ = call("DELETE", f"/api/comments/{c2.get('id')}")
check("удаление без токена -> 401", status == 401)
status, _ = call("DELETE", f"/api/comments/{c2.get('id')}", token=worker)
check("автор удаляет свой комментарий", status == 200)
status, _ = call("DELETE", f"/api/comments/{c2.get('id')}", token=worker)
check("удалить ещё раз -> 404", status == 404)
status, _ = call("DELETE", f"/api/comments/{uuid.uuid4()}", token=owner)
check("несуществующий комментарий -> 404", status == 404)
status, _ = call("DELETE", f"/api/comments/{c3.get('id')}", token=owner)
check("владелец проекта удаляет любой комментарий (свой)", status == 200)
status, page = call("GET", f"/api/tasks/{gt}/comments", token=owner)
check("остался один комментарий", status == 200 and [c["content"] for c in page["items"]] == ["Первый"], page)

status, extra = call("POST", f"/api/tasks/{gt}/comments", {"content": "Комментарий worker"}, worker)
check("worker пишет ещё один комментарий -> 201", status == 201, extra)
status, _ = call("DELETE", f"/api/comments/{extra.get('id')}", token=owner)
check("владелец проекта удаляет чужой комментарий", status == 200)

print("--- комментарии исчезают вместе с задачей")
status, _ = call("DELETE", f"/api/tasks/{pt}", token=owner)
check("удалить задачу с комментарием", status == 200)
status, _ = call("GET", f"/api/tasks/{pt}/comments", token=owner)
check("комментарии удалённой задачи -> 404", status == 404)
status, _ = call("DELETE", f"/api/comments/{c4.get('id')}", token=owner)
check("комментарий удалённой задачи -> 404", status == 404)
status, _ = call("DELETE", f"/api/projects/{pid}", token=owner)
check("удалить проект вместе с задачами и комментариями", status == 200)

print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
