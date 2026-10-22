# Шаг 5 — роуты групп (инструкция для Типа 2)

**Твоя задача:** написать один файл — `backend/app/routes/groups.py` — со всеми эндпоинтами групп.
Образец уже готов: `backend/app/routes/projects.py`. Тебе почти ничего не нужно придумывать —
нужно **внимательно скопировать образец и заменить названия** по таблице ниже.

**Срок:** 5–6 рабочих дней (день 1 — подготовка и чтение, дни 2–5 — эндпоинты, день 6 — проверка и Pull Request).

**Что можно менять:** только создать `groups.py` + `scripts/smoke_groups.py` и в `app/__init__.py` убрать `# ` у двух строк (см. раздел 6).
**Что НЕЛЬЗЯ трогать:** `app/models/`, `app/permissions.py`, `app/api_utils.py`, `app/routes/projects.py`, `app/auth.py`.
Если кажется, что без правки этих файлов никак — не правь, а напиши бэкенд-лиду.

---

## 0. Установка и подготовка (день 1)

### Один раз установить

1. **Git** — https://git-scm.com (при установке всё по умолчанию).
2. **Docker Desktop** — https://www.docker.com/products/docker-desktop
   На Windows при установке оставь включённым WSL 2, после установки перезагрузи компьютер.
   **Docker Desktop должен быть запущен** (значок кита в трее) каждый раз, когда работаешь с проектом.
3. **VS Code** (или любой редактор кода).

Проверка (в PowerShell): `git --version` и `docker --version` — оба должны показать версию.

### Скачать проект

Бэкенд-лид должен добавить тебя в репозиторий на GitHub (Settings → Collaborators) — прими приглашение на почте.

```powershell
git clone <ссылка на репозиторий> to-do-project
cd to-do-project\crewsy
cp .env.example .env
```

Открой файл `.env` и в строке `JWT_SECRET=` напиши любую длинную случайную строку (минимум 32 символа).
Остальное в `.env` не меняй. **Файл `.env` никогда не коммитим** (он уже в `.gitignore`).

### Запустить

Тебе нужен только бэкенд и база, фронтенд не нужен (так быстрее):

```powershell
docker compose up --build db backend
```

Первый запуск — 5–10 минут (скачиваются образы). Окно с логами оставь открытым.
Дальше открой **второе** окно PowerShell, перейди в ту же папку `to-do-project\crewsy` и выполни:

```powershell
docker compose exec backend flask db upgrade
docker compose exec backend python scripts/smoke_projects.py
```

- первая команда создаёт таблицы в твоей базе (нужна один раз);
- вторая — проверка. В конце должно быть `ВСЁ В ПОРЯДКЕ`. Если нет — не начинай, напиши бэкенд-лиду.

Остановить всё: в окне с логами `Ctrl+C`, затем `docker compose down`.
Запустить снова в следующие дни: `docker compose up db backend` (без `--build`, если код проекта не менялся).

**Если что-то не работает:**
- `Cannot connect to the Docker daemon` / `error during connect` — не запущен Docker Desktop;
- `port is already allocated` — порт занят другой программой (чаще всего локальный PostgreSQL на 5432) — закрой её или напиши бэкенд-лиду;
- в проверке `relation "users" does not exist` — забыл `flask db upgrade`;
- Docker Desktop не устанавливается или пишет про виртуализацию — напиши бэкенд-лиду.

### Создать свою ветку

```powershell
git checkout main
git pull
git checkout -b feature/groups-crud
```

Миграции создавать **не нужно** — таблицы групп уже описаны в проекте, `flask db upgrade` их создал.

**Обязательно прочитай (1–2 часа, не торопись):**
1. `backend/app/permissions.py` — комментарии сверху и названия функций;
2. `backend/app/routes/projects.py` целиком — особенно текст в начале файла.

---

## 1. Как устроен любой роут

Возьмём `update_project` из `projects.py`:

```python
@projects_bp.route('/<uuid:project_id>', methods=['PATCH'])
@jwt_required()                                                          # 1. без токена не пустит
def update_project(project_id):
    _, project, _ = require_project_permission(project_id, "project.edit")  # 2. проверка прав
    data = load_json(ProjectSchema())                                    # 3. проверка тела запроса
    project.name = clean_name(data['name'])                              # 4. работа с БД
    db.session.commit()                                                  # 5. сохранить!
    return jsonify(_project_dict(project))                               # 6. ответ
```

Правила, которые одинаковы везде:
- ошибки — **только** `raise ApiError("текст", код)`. Никогда `return jsonify({"error": ...})`;
- в путях ID пишем как `<uuid:group_id>` (не просто `<group_id>`);
- после любых изменений в БД — `db.session.commit()`;
- создание → ответ с кодом **201**: `return jsonify(...), 201`;
- удаление → `return jsonify({"deleted": True})`.

---

## 2. Шпаргалка по функциям прав (`app/permissions.py`)

| Функция | Когда использовать | Что возвращает |
|---|---|---|
| `require_project_member(project_id)` | любой участник проекта | `(user, project, project_member)` |
| `require_project_permission(project_id, "право")` | в проекте нужно право | `(user, project, project_member)` |
| `require_group_access(group_id)` | любой участник проекта, который смотрит группу | `(user, group, project_member)` |
| `require_group_permission(group_id, "право")` | в группе нужно право | `(user, group, perms)` |
| `effective_group_permissions(group, user, project_member)` | узнать все права человека в группе | множество прав |
| `role_permissions(role)` | права одной роли | множество прав |
| `ensure_can_grant(perms, нужные_права, "сообщение")` | защита от повышения прав | ничего (или 403) |
| `ordered(права, GROUP_PERMISSIONS)` | убрать дубли и упорядочить права | список |
| `create_default_group_roles(group)` | создать роли Admin и Member для новой группы | `{"Admin": роль, "Member": роль}` |

**Важно:** `require_group_permission` возвращает **`perms`** (все права человека в группе) третьим значением.
В `projects.py` на этом месте стоит `me` (участник) — поэтому `role_permissions(me.role)` превращается просто в `perms`.

**Как работают права (запомни):**
- у каждой роли есть список прав, например `["task.create", "task.edit"]`;
- права роли **в проекте** действуют и во всех группах проекта;
- права роли **в группе** действуют только в этой группе;
- итог в группе = права в проекте + права в группе (это уже считает `require_group_permission`);
- любой участник проекта может **смотреть** любую группу проекта;
- не участнику проекта функции отвечают `404`, а не `403` — так и должно быть.

---

## 3. Что нужно написать — 11 эндпоинтов

| # | Метод и путь | Кто может | Образец в `projects.py` | Что отличается |
|---|---|---|---|---|
| 1 | `GET /api/groups/project/<project_id>` | любой участник проекта | `get_project` / `list_roles` | берём `project.groups` |
| 2 | `POST /api/groups/` | право `group.create` в проекте | `create_project` | **раздел 5.1** |
| 3 | `GET /api/groups/<group_id>` | любой участник проекта | `get_project` | **раздел 5.2** |
| 4 | `PATCH /api/groups/<group_id>` | право `group.edit` | `update_project` | + проверка дубля: `_group_name_taken(group.project_id, name, exclude_id=group.id)` (как в `update_role`) |
| 5 | `DELETE /api/groups/<group_id>` | право `group.delete` | `delete_project` | **раздел 5.3** |
| 6 | `GET /api/groups/<group_id>/roles` | любой участник проекта | `list_roles` | замены по таблице |
| 7 | `POST /api/groups/<group_id>/roles` | право `role.manage` | `create_role` | замены по таблице |
| 8 | `PATCH /api/groups/<group_id>/roles/<role_id>` | право `role.manage` | `update_role` | **нет** роли Creator |
| 9 | `DELETE /api/groups/<group_id>/roles/<role_id>` | право `role.manage` | `delete_role` | **нет** роли Creator |
| 10 | `PATCH /api/groups/<group_id>/members/<user_id>` | право `member.manage` | `change_member_role` | **нет** владельца и Creator |
| 11 | `DELETE /api/groups/<group_id>/members/<user_id>` | `member.manage` или сам | `remove_member` | **раздел 5.4** |

Делай **по порядку**, после каждого эндпоинта проверяй (раздел 7).

### Таблица замен при копировании из `projects.py`

| В `projects.py` | В `groups.py` |
|---|---|
| `projects_bp` | `groups_bp` |
| `Project`, `ProjectRole`, `ProjectMember`, `ProjectInvite` | `Group`, `GroupRole`, `GroupMember`, `GroupInvite` |
| `project`, `project_id` | `group`, `group_id` |
| `PROJECT_PERMISSIONS` | `GROUP_PERMISSIONS` |
| `require_project_member(...)` | `require_group_access(...)` |
| `require_project_permission(...)` | `require_group_permission(...)` |
| `role_permissions(me.role)` | `perms` |
| `_project_dict` | `_group_dict` |
| `ProjectSchema` | `GroupUpdateSchema` |

**Удалить при копировании:** всё, что связано с `CREATOR_ROLE_NAME` (роли Creator в группах нет) и с `project.owner_id` (у группы нет «владельца»).

---

## 4. Начало файла (скопируй целиком)

```python
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from marshmallow import Schema, fields, validate, EXCLUDE
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.api_utils import ApiError, load_json, clean_name
from app.models import Group, GroupRole, GroupMember, GroupInvite, Task
from app.permissions import (
    GROUP_PERMISSIONS, create_default_group_roles,
    require_project_member, require_project_permission,
    require_group_access, require_group_permission,
    effective_group_permissions, role_permissions, ensure_can_grant, ordered,
)

groups_bp = Blueprint('groups', __name__)


# ---------- схемы запросов ----------
class GroupCreateSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    project_id = fields.UUID(required=True)
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))


class GroupUpdateSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))


class RoleSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    name = fields.Str(required=True, validate=validate.Length(min=1, max=100))
    permissions = fields.List(
        fields.Str(validate=validate.OneOf(GROUP_PERMISSIONS)),
        load_default=list,
    )


class MemberRoleSchema(Schema):
    class Meta:
        unknown = EXCLUDE
    role_id = fields.UUID(required=True)


# ---------- сериализаторы (превращают объект БД в словарь для JSON) ----------
def _iso(dt):
    return dt.isoformat() if dt else None


def _group_dict(group):
    return {
        "id": str(group.id),
        "project_id": str(group.project_id),
        "created_by": str(group.created_by),
        "name": group.name,
        "created_at": _iso(group.created_at),
    }


def _role_dict(role):
    return {
        "id": str(role.id),
        "name": role.name,
        "permissions": list(role.permissions or []),
        "created_at": _iso(role.created_at),
    }


def _member_dict(member):
    return {
        "id": str(member.id),
        "user_id": str(member.user_id),
        "username": member.user.username,
        "role_id": str(member.role_id),
        "role_name": member.role.name,
        "joined_at": _iso(member.joined_at),
    }


# ---------- вспомогательные функции ----------
def _get_role_or_404(group, role_id):
    role = GroupRole.query.filter_by(id=role_id, group_id=group.id).first()
    if role is None:
        raise ApiError("Role not found", 404)
    return role


def _get_member_or_404(group, user_id):
    member = GroupMember.query.filter_by(group_id=group.id, user_id=user_id).first()
    if member is None:
        raise ApiError("Member not found", 404)
    return member


def _group_name_taken(project_id, name, exclude_id=None):
    """Имя группы уникально в проекте (без учёта регистра)."""
    query = Group.query.filter(
        Group.project_id == project_id,
        func.lower(Group.name) == name.lower(),
    )
    if exclude_id is not None:
        query = query.filter(Group.id != exclude_id)
    return query.first() is not None


def _role_name_taken(group_id, name, exclude_id=None):
    """Имя роли уникально в группе (без учёта регистра)."""
    query = GroupRole.query.filter(
        GroupRole.group_id == group_id,
        func.lower(GroupRole.name) == name.lower(),
    )
    if exclude_id is not None:
        query = query.filter(GroupRole.id != exclude_id)
    return query.first() is not None
```

Дальше — эндпоинты 1–11 по порядку.

---

## 5. Эндпоинты, которые нельзя просто скопировать

### 5.1 Создание группы (эндпоинт 2)

Тут есть **логика**, которой нет в образце: вместе с группой создаются роли Admin и Member,
а создатель группы сразу становится её участником с ролью Admin.

```python
@groups_bp.route('/', methods=['POST'])
@jwt_required()
def create_group():
    data = load_json(GroupCreateSchema())
    user, project, _ = require_project_permission(data['project_id'], "group.create")
    name = clean_name(data['name'])
    if _group_name_taken(project.id, name):
        raise ApiError("Group with this name already exists", 409)

    group = Group(project=project, created_by=user.id, name=name)
    db.session.add(group)
    roles = create_default_group_roles(group)                       # роли Admin и Member
    db.session.add(GroupMember(group=group, user=user, role=roles["Admin"]))  # автор = Admin группы
    try:
        db.session.commit()
    except IntegrityError:          # два одинаковых запроса одновременно
        db.session.rollback()
        raise ApiError("Group with this name already exists", 409)
    return jsonify(_group_dict(group)), 201
```

### 5.2 Просмотр группы (эндпоинт 3)

Отличие от проекта: права считаем через `effective_group_permissions` (права проекта + права группы).

```python
@groups_bp.route('/<uuid:group_id>', methods=['GET'])
@jwt_required()
def get_group(group_id):
    user, group, project_member = require_group_access(group_id)
    perms = effective_group_permissions(group, user, project_member)
    members = sorted(group.members, key=lambda m: m.joined_at)
    return jsonify({
        **_group_dict(group),
        "members": [_member_dict(m) for m in members],
        "my_permissions": sorted(perms),
    })
```

### 5.3 Удаление группы (эндпоинт 5)

**Ловушка:** задачи группы удалять нельзя — это чужая работа. Перед удалением группы
у её задач надо обнулить `group_id` (они станут задачами «на весь проект»). Без этой строки будет ошибка 500.

```python
@groups_bp.route('/<uuid:group_id>', methods=['DELETE'])
@jwt_required()
def delete_group(group_id):
    _, group, _ = require_group_permission(group_id, "group.delete")
    Task.query.filter_by(group_id=group.id).update({"group_id": None})   # задачи остаются!
    db.session.delete(group)
    db.session.commit()
    return jsonify({"deleted": True})
```

### 5.4 Исключение участника из группы (эндпоинт 11)

Отличия от проекта: нет владельца, нет «чистки» связанных данных. Выйти из группы может любой сам;
исключить другого — только с правом `member.manage` и только того, у кого прав не больше, чем у тебя.

```python
@groups_bp.route('/<uuid:group_id>/members/<uuid:user_id>', methods=['DELETE'])
@jwt_required()
def remove_member(group_id, user_id):
    user, group, project_member = require_group_access(group_id)
    target = _get_member_or_404(group, user_id)

    if target.user_id != user.id:                       # исключаем другого человека
        perms = effective_group_permissions(group, user, project_member)
        if "member.manage" not in perms:
            raise ApiError("Forbidden: 'member.manage' permission required", 403)
        ensure_can_grant(perms, role_permissions(target.role),
                         "You can't remove a member with higher permissions")

    db.session.delete(target)
    db.session.commit()
    return jsonify({"deleted": True})
```

---

## 6. Подключить в приложение

В `backend/app/__init__.py` найди две закомментированные строки и убери `# `:

```python
    # from app.routes.groups import groups_bp                       <- убрать "# "
    # app.register_blueprint(groups_bp, url_prefix='/api/groups')   <- убрать "# "
```

Сохрани файл — Flask сам перезапустится. Следи за логами: `docker compose logs -f backend`
(выйти — Ctrl+C). Если там красный `Traceback` — читай **последнюю** строку, там написано, что сломалось.

---

## 7. Проверка

Скопируй `backend/scripts/smoke_projects.py` в `backend/scripts/smoke_groups.py` и измени сценарий.
Скрипт должен проверить (на каждый пункт — одна проверка `check(...)`):

1. зарегистрировать пользователя, создать проект;
2. создать группу → `201`; создать группу с тем же названием → `409`;
3. список групп проекта (`GET /api/groups/project/<id>`) содержит её;
4. детали группы: один участник — создатель, роль `Admin`;
5. роли группы: `Admin` и `Member`;
6. переименовать группу → `200`;
7. создать роль «Главный разработчик» с правами `["task.create", "task.edit"]` → `201`; дубликат → `409`; право `"god.mode"` → `400`;
8. переименовать роль; удалить роль → `200`;
9. чужой пользователь (другой зарегистрированный) на любой роут группы → `404`;
10. запрос без токена → `401`;
11. удалить группу → `200`, затем `GET` этой группы → `404`.

Запуск:

```bash
docker compose exec backend python scripts/smoke_groups.py
```

Все пункты должны быть `PASS`.

---

## 8. Типичные ошибки

- забыл `@jwt_required()` над роутом — роут открыт всем;
- написал `<group_id>` вместо `<uuid:group_id>` в пути;
- забыл `db.session.commit()` — ответ приходит, а в базе ничего нет;
- вернул `return jsonify({"error": ...}), 400` вместо `raise ApiError(...)`;
- забыл импорт — в логах `NameError`;
- в `RoleSchema` оставил `PROJECT_PERMISSIONS` вместо `GROUP_PERMISSIONS`;
- забыл `Task.query...update(...)` при удалении группы — ошибка 500;
- забыл `, 201` после создания.

---

## 9. Как сдавать

```bash
git add backend/app/routes/groups.py backend/app/__init__.py backend/scripts/smoke_groups.py
git commit -m "feat(backend): groups CRUD, group roles and members"
git push -u origin feature/groups-crud
```

Потом на GitHub открой Pull Request в `main`. В описании напиши, что прогнал `smoke_groups.py` и всё `PASS`.
**Сам в `main` не мержи** — ревью делает бэкенд-лид.

Что проверит ревьюер: у каждого роута есть `@jwt_required()` и проверка прав; ошибки только через `ApiError`;
после изменений есть `commit()`; при удалении группы задачи не удаляются; smoke-скрипт проходит.

## 10. Если застрял

1. Посмотри логи: `docker compose logs backend`. Читай последнюю строку ошибки.
2. Сравни свой роут с образцом в `projects.py` построчно.
3. Не получается больше 2 часов — пиши бэкенд-лиду: что делал, какая ошибка (текст из логов), какой код.
