# Шаг 5 — что добавилось в API (для Типа 3 и фронтендера)

Этот документ нужно перенести в `openapi.yaml` / `api-contract.html`. Группы (раздел 3) делает Тип 2 — они появятся позже.

## 1. Общие правила (для всех новых эндпоинтов)

- Все эндпоинты ниже требуют заголовок `Authorization: Bearer <token>`.
- Формат ошибки всегда `{"error": "текст"}`. Для ошибок валидации (400) добавляется `"details": {...}`; для 403 при выдаче прав — `"missing": [...]`.
- Создание (`POST`, которые что-то создают) отвечает **201** (регистрация и логин остаются **200**, как в контракте).
- Удаление отвечает **200** с телом `{"deleted": true}`.
- Если человек **не участник** проекта, любой запрос к проекту/группе даёт **404** (а не 403) — чтобы не раскрывать существование проекта.
- Пути с UUID: неправильный UUID в пути → 404.
- Слэш в конце пути не важен: `/api/projects` и `/api/projects/` работают одинаково.

## 2. Проекты, роли и участники (готово)

| Метод и путь | Право | Тело запроса | Ответ |
|---|---|---|---|
| `GET /api/projects/permissions` | любой вошедший | — | `{"project": [...], "group": [...]}` — справочник прав |
| `GET /api/projects/` | — | — | `[Project]` — проекты, где я участник |
| `POST /api/projects/` | любой вошедший | `{"name"}` | `Project`, **201**. Создаёт роли Creator/Admin/Member, автор = Creator |
| `GET /api/projects/{id}` | участник | — | `ProjectDetail` (см. ниже) |
| `PATCH /api/projects/{id}` | `project.edit` | `{"name"}` | `Project` |
| `DELETE /api/projects/{id}` | `project.delete` | — | `{"deleted": true}`. Удаляет всё содержимое проекта |
| `GET /api/projects/{id}/roles` | участник | — | `[Role]` |
| `POST /api/projects/{id}/roles` | `role.manage` | `{"name", "permissions": [...]}` | `Role`, **201** |
| `PATCH /api/projects/{id}/roles/{roleId}` | `role.manage` | `{"name"?, "permissions"?}` | `Role` |
| `DELETE /api/projects/{id}/roles/{roleId}` | `role.manage` | — | `{"deleted": true}`. 409, если роль назначена людям |
| `PATCH /api/projects/{id}/members/{userId}` | `member.manage` | `{"role_id"}` | `Member` |
| `DELETE /api/projects/{id}/members/{userId}` | `member.manage` или сам | — | `{"deleted": true}` |

**Project:** `{id, name, owner_id, created_at}`

**ProjectDetail:** Project + `members: [Member]`, `my_role` (имя роли), `my_permissions: [строки]`, `is_owner` (bool).
Фронтенд показывает/прячет кнопки по `my_permissions`.

**Role:** `{id, name, permissions: [строки], created_at}`

**Member:** `{id, user_id, username, role_id, role_name, joined_at}`

**Ограничения (возвращают 403):**
- роль `Creator` нельзя менять, удалять и назначать; создателя проекта нельзя исключить и сменить ему роль;
- нельзя выдать роль/права, которых нет у тебя самого (в ответе `missing` — какие права);
- нельзя менять роль и исключать участника, у которого прав больше, чем у тебя.
- Имена ролей уникальны в проекте без учёта регистра (409).

**Что убрано относительно прежнего контракта:** `POST /api/projects/{id}/members` (добавить участника по `user_id`) не реализован —
в проект попадают только по приглашению (шаг 6, см. `step6-api-changes.md`).

## 3. Группы (делает Тип 2 — те же формы ответов)

| Метод и путь | Право |
|---|---|
| `GET /api/groups/project/{projectId}` | участник проекта |
| `POST /api/groups/` `{"project_id","name"}` | `group.create` (проект) → 201 |
| `GET /api/groups/{id}` | участник проекта (в ответе `members`, `my_permissions`) |
| `PATCH /api/groups/{id}` `{"name"}` | `group.edit` |
| `DELETE /api/groups/{id}` | `group.delete`. Задачи группы остаются в проекте без группы |
| `GET/POST /api/groups/{id}/roles` | участник / `role.manage` |
| `PATCH/DELETE /api/groups/{id}/roles/{roleId}` | `role.manage` |
| `PATCH/DELETE /api/groups/{id}/members/{userId}` | `member.manage` (выйти самому можно всегда) |

## 4. Права (строки в `permissions`)

| Право | Что даёт |
|---|---|
| `project.edit`, `project.delete` | переименовать / удалить проект (только на уровне проекта) |
| `group.create`, `group.edit`, `group.delete` | управление группами (только на уровне проекта) |
| `role.manage` | создавать/менять/удалять роли |
| `member.manage` | менять роли и исключать участников |
| `invite.create` | создавать приглашения (шаг 6) |
| `task.create`, `task.edit`, `task.delete`, `task.assign` | работа с задачами (шаг 8) |
| `task.complete`, `comment.write` | отмечать задачи выполненными / писать комментарии |

Права роли **проекта** действуют во всех группах проекта; права роли **группы** — только в своей группе.
Смотреть проект, группы и задачи может любой участник проекта.

## 5. Роли по умолчанию

- Проект: **Creator** (все права, не изменяется), **Admin** (все, кроме `project.delete`), **Member** (без прав — только просмотр; рабочие права человек получает ролью в своей группе).
- Группа: **Admin** (все права группы), **Member** (`task.complete`, `comment.write`). Создатель группы автоматически становится её Admin.
- Admin и Member можно переименовать, изменить и удалить; можно создавать свои роли («Главный разработчик» и т.п.).

## 6. Нужно согласовать с фронтендером

Текущий `src/api/client.js` ожидает не то, что отдаёт бэкенд:

| Фронтенд ждёт | Бэкенд отдаёт сейчас |
|---|---|
| базовый путь `/api/v1` | `/api` |
| ошибка в `data.error.message` | ошибка строкой в `data.error` |
| `GET /users/me` | такого эндпоинта нет |
| `GET/POST /projects/{id}/tasks`, `PATCH /tasks/{id}/status` | задачи — шаг 8, пути по контракту: `/api/tasks/...` |

Предлагаю менять **фронтенд** (две строки в `client.js`: `base = '/api'` и `data?.error`), а не бэкенд.
