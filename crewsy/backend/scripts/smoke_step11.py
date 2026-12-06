"""Шаг 11 (ML-2): проверка правил подсчёта «записей о работе» (app/ml/features.py).

Создаёт в базе маленький проект с задачами, у которых известны все времена, считает записи
и сравнивает с ожидаемым. В конце удаляет проект. Работает напрямую с базой, поэтому запускается в контейнере:
    docker compose exec backend python scripts/smoke_step11.py
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app, db  # noqa: E402
from app.ml.features import work_records, record_to_row  # noqa: E402
from app.models import User, Project, Task, TaskAssignee, TaskStatusEvent, Tag, TaskTag  # noqa: E402

failures = []


def check(name, condition, details=None):
    print(("PASS  " if condition else "FAIL  ") + name)
    if not condition:
        failures.append(name)
        if details is not None:
            print("      получили:", details)


def main():
    t0 = datetime(2026, 1, 5, 9, 0, tzinfo=timezone.utc)
    h = lambda hours: t0 + timedelta(hours=hours)  # noqa: E731

    with create_app().app_context():
        suffix = uuid.uuid4().hex[:8]
        users = [User(username=f"feat{i}_{suffix}", email=f"feat{i}_{suffix}@example.com",
                      password_hash=generate_password_hash("123456")) for i in range(2)]
        db.session.add_all(users)
        db.session.flush()
        a, b = users
        project = Project(name=f"Features smoke {suffix}", owner_id=a.id)
        db.session.add(project)
        db.session.flush()
        docker = Tag(project_id=project.id, name="docker")
        api = Tag(project_id=project.id, name="api")

        def task(title, status, created, events, assignees, tags=(), due=None, done=None):
            item = Task(project=project, created_by=a.id, title=title, status=status,
                        created_at=created, due_at=due, completed_at=done)
            db.session.add(item)
            for user, assigned in assignees:
                db.session.add(TaskAssignee(task=item, user_id=user.id, assigned_at=assigned))
            for frm, to, at in events:
                db.session.add(TaskStatusEvent(task=item, user_id=a.id, from_status=frm, to_status=to, created_at=at))
            for tag in tags:
                item.tag_links.append(TaskTag(tag=tag))
            return item

        # 1) обычная: в работу через 2 ч, готово через 10 ч, срок не нарушен
        t1 = task("normal", "done", h(0), [(None, "todo", h(0)), ("todo", "in_progress", h(2)),
                                           ("in_progress", "done", h(12))],
                  [(a, h(1))], tags=[docker, api], due=h(24), done=h(12))
        # 2) без «В работу»: время считается от назначения; опоздала
        t2 = task("no progress", "done", h(0), [(None, "todo", h(0)), ("todo", "done", h(30))],
                  [(a, h(6))], tags=[docker], due=h(20), done=h(30))
        # 3) переоткрыта: done -> in_progress -> done, время до последнего done
        t3 = task("reopened", "done", h(1), [(None, "todo", h(1)), ("todo", "in_progress", h(3)),
                                             ("in_progress", "done", h(8)), ("done", "in_progress", h(9)),
                                             ("in_progress", "done", h(11))],
                  [(a, h(1))], done=h(11))
        # 4) два исполнителя -> две записи
        t4 = task("pair", "done", h(40), [(None, "todo", h(40)), ("todo", "in_progress", h(41)),
                                          ("in_progress", "done", h(45))],
                  [(a, h(40)), (b, h(40))], tags=[api], done=h(45))
        # 5) в работе и 6) не начата — записей не дают
        task("in progress", "in_progress", h(0), [(None, "todo", h(0)), ("todo", "in_progress", h(1))], [(b, h(0))])
        task("todo", "todo", h(0), [(None, "todo", h(0))], [(b, h(0))])
        db.session.commit()

        records = work_records(project.id, now=h(100))
        by = {(r["task_id"], r["username"]): r for r in records}
        r1, r2, r3 = by.get((str(t1.id), a.username)), by.get((str(t2.id), a.username)), by.get((str(t3.id), a.username))

        check("записей 5: незаконченные задачи не считаются, у пары — две записи", len(records) == 5, records)
        check("обычная: 10 ч от «В работу» до «Готово», теги по алфавиту, без опоздания",
              r1 and r1["duration_hours"] == 10 and r1["tags"] == ["api", "docker"] and not r1["overdue"], r1)
        check("без «В работу»: 24 ч от назначения, опоздала",
              r2 and r2["duration_hours"] == 24 and r2["overdue"], r2)
        check("переоткрытая: 8 ч до последнего «Готово», reopen_count = 1",
              r3 and r3["duration_hours"] == 8 and r3["reopen_count"] == 1, r3)
        check("пара: запись у каждого исполнителя",
              (str(t4.id), a.username) in by and (str(t4.id), b.username) in by)
        check("загрузка: во время задачи 2 у человека уже шли задачи 1 и 3",
              r2 and r2["workload"] == 2, r2)
        check("загрузка: задачу 3 начал, когда уже шла задача 1", r3 and r3["workload"] == 1, r3)
        check("загрузка: задачу 1 начал первой — 0", r1 and r1["workload"] == 0, r1)
        row = record_to_row(r1) if r1 else {}
        check("строка CSV: теги через пробел, overdue = 0", row.get("tags") == "api docker" and row.get("overdue") == 0, row)

        db.session.delete(project)
        db.session.commit()
        for user in users:
            db.session.delete(user)
        db.session.commit()

    print()
    if failures:
        print(f"ПРОВАЛЕНО: {len(failures)} проверок")
        sys.exit(1)
    print("ВСЁ В ПОРЯДКЕ")


if __name__ == "__main__":
    main()
