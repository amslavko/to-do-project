# Шаг 8 — задачи, исполнители, комментарии: что добавилось в API

Этот документ нужно перенести в `openapi.yaml` / `api-contract.html`. Общие правила те же, что в `step5-api-changes.md`
(`Authorization: Bearer`, ошибки `{"error": "..."}`, создание — **201**, удаление — **200** `{"deleted": true}`,
не участнику проекта — **404**, а не 403).

Задачи и исполнители — готово. Комментарии делает Тип 2 (раздел 4) — формы ответов уже зафиксированы здесь.

## 1. Задачи

| Метод и путь | Право | Тело запроса | Ответ |
|---|---|---|---|
| `GET /api/projects/{id}/tasks` | участник | — (см. фильтры ниже) | `{items: [Task], page, limit, total}` |
| `POST /api/projects/{id}/tasks` | `task.create` в группе задачи (или в проекте, если без группы) | `{title, description?, group_id?, priority?, due_at?, assignee_ids?}` | `Task`, **201** |
| `GET /api/tasks/{id}` | участник | — | `Task` + `my_permissions` |
| `PATCH /api/tasks/{id}` | `task.edit` (если меняется **только** `status` — достаточно `task.complete`) | любые из `{title, description, group_id, priority, status, due_at}` | `Task` |
| `PATCH /api/tasks/{id}/status` | `task.edit` или `task.complete` | `{status}` | `{id, status, completed_at}` |
| `DELETE /api/tasks/{id}` | `task.delete` | — | `{"deleted": true}`. Удаляет и комментарии, и назначения |

**Task:**
```json
{
  "id": "uuid", "project_id": "uuid", "group_id": "uuid | null", "created_by": "uuid",
  "title": "Сделать логин", "description": "…" , "status": "todo", "priority": "high",
  "due_at": "2026-12-01T12:00:00+00:00", "created_at": "…", "completed_at": null,
  "comments_count": 3,
  "assignees": [{"user_id": "uuid", "username": "anna"}]
}
```

- `status`: `todo` | `in_progress` | `done`. При переходе в `done` сервер ставит `completed_at`, при выходе из `done` — `null`.
  Повторный `done` не сдвигает `completed_at`.
- `priority`: `low` | `medium` | `high` | `critical` (по умолчанию `medium`).
- `due_at`: ISO-дата. Время без часового пояса считается UTC. `null` — срока нет. В ответе время может прийти со смещением (`+01:00`) — это тот же момент времени.
- `group_id: null` — задача всего проекта. Группа должна принадлежать **этому** проекту, иначе 404.
- Исполнители при создании должны быть участниками проекта (иначе 400 + `missing: [...]`), нужно ещё и право `task.assign`.
- В `PATCH` можно переносить задачу между группами и возвращать в проект (`group_id: null`):
  нужно право `task.edit` и в старом, и в новом месте.
- `PATCH` без полей или с пустым `title` — 400.

### Фильтры списка (`GET /api/projects/{id}/tasks`)

| Параметр | Что делает |
|---|---|
| `status` | `todo`, `in_progress`, `done`; можно несколько через запятую (`status=todo,in_progress`) |
| `priority` | `low`, `medium`, `high`, `critical`; можно несколько |
| `group_id` | uuid группы; значение `none` — задачи без группы |
| `assignee_id` | uuid исполнителя; значение `me` — мои задачи |
| `q` | поиск по `title` и `description`, без учёта регистра |
| `due_before`, `due_after` | ISO-дата / дата-время (включительно) |
| `sort` | `created_at`, `due_at`, `priority`; префикс `-` — по убыванию. По умолчанию `-created_at`. Задачи без срока всегда в конце при сортировке по `due_at` |
| `page`, `limit` | пагинация. `limit` от 1 до 100 (по умолчанию 20), `page` от 1 |

Любой неверный параметр (`limit=1000`, `status=wat`, `group_id=abc`, …) → 400.
**Для доски на фронтенде** нужно передавать `limit=100` — иначе придёт только 20 задач.

## 2. Исполнители

| Метод и путь | Право | Тело | Ответ |
|---|---|---|---|
| `POST /api/tasks/{id}/assignees` | `task.assign` | `{user_id}` | `{id, task_id, user_id, username, assigned_at}`, **201** |
| `DELETE /api/tasks/{id}/assignees/{userId}` | `task.assign` | — | `{"deleted": true}` |

- Исполнитель должен быть участником проекта (400), нельзя назначить дважды (409). Снять того, кто не назначен — 404.

## 3. Права на задачи

Права человека на задачу = права его роли в проекте **плюс** права его роли в группе задачи (если задача в группе и он в ней состоит).
Для задачи без группы работают только права проекта. Смотреть задачи может любой участник проекта.

Пример: участник группы «Backend» с ролью группы `Member` (по умолчанию `task.complete` + `comment.write`)
может двигать статус и писать комментарии **только в задачах «Backend»**, но не может создавать и править задачи.

`GET /api/tasks/{id}` возвращает `my_permissions` — список прав человека на эту задачу. Фронтенд прячет кнопки по нему
(например, нет `task.edit` — не показываем «Редактировать»).

## 4. Комментарии (делает Тип 2)

| Метод и путь | Право | Тело | Ответ |
|---|---|---|---|
| `GET /api/tasks/{id}/comments` | участник | — | `{items: [Comment], page, limit, total}` — от старых к новым |
| `POST /api/tasks/{id}/comments` | `comment.write` на задачу | `{content}` (1–5000 символов, пробелы по краям обрезаются) | `Comment`, **201** |
| `DELETE /api/comments/{id}` | автор или владелец проекта | — | `{"deleted": true}` |

**Comment:** `{id, task_id, user: {id, username}, content, created_at}`

## 5. Что изменилось относительно прежнего контракта

| Было в `api-contract.html` | Сделано | Почему |
|---|---|---|
| `DELETE …` → `204 No Content` | `200 {"deleted": true}` | как везде в проекте (шаг 5) |
| Исполнителей назначает `task.edit` | нужно право `task.assign` | в системе прав уже есть отдельное право `task.assign` |
| Статус меняет `task.edit` | `task.edit` **или** `task.complete` | иначе участник группы не сможет двигать карточки, а `task.complete` создано именно для этого |
| Комментарии пишет любой участник | нужно право `comment.write` | в системе прав уже есть `comment.write`; участник проекта без роли в группе только смотрит |
| `priority`: low / medium / high | + `critical` | `critical` уже есть в модели `Task` |
| Список: `L(T)` без деталей | + `comments_count` в каждой задаче, `username` в исполнителях | чтобы не делать запрос на каждую карточку |
| `sort` без значения по умолчанию | по умолчанию `-created_at` | |

## 6. Что должен знать фронтендер

- Клиент `src/api/client.js` уже обращается по правильным путям (`/projects/{id}/tasks`, `/tasks/{id}`, `/tasks/{id}/status`).
  Достаточно заменить моковые данные вызовами `tasks.list(projectId, 'limit=100')` и т. д.
- `tasks.list` возвращает объект `{items, page, limit, total}`, а не массив.
- Для регистрации поле называется `username` (не `name`), в ответе токен лежит в поле `token`.
- `status` для перетаскивания карточек: `tasks.status(id, 'in_progress')`; ответ — `{id, status, completed_at}`.
- Комментарии появятся после merge работы Типа 2; до этого `/api/tasks/{id}/comments` отвечает 404.
