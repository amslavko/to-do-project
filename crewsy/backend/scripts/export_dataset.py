"""Выгрузка датасета для обучения и оценки (шаг 11, ML-2).

Сохраняет «записи о работе» проекта (см. app/ml/features.py) в CSV:
одна строка = один исполнитель × одна сделанная задача.
Колонки: task_id, user_id, username, group_id, tags (через пробел), priority, created_at,
started_at, done_at, duration_hours, reopen_count, overdue (0/1), workload.

Запуск (из папки crewsy):
    docker compose exec backend python scripts/export_dataset.py
        --project "Crewsy Demo (ML)"   имя или id проекта (по умолчанию — демо-проект)
        --out ml_data/tasks.csv        куда сохранить (папка ml_data в git не попадает)
Файл появится у вас в backend/ml_data/ — его можно открыть в Excel или в ноутбуке (pandas).
"""
import argparse
import csv
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db  # noqa: E402
from app.ml.features import CSV_FIELDS, record_to_row, work_records  # noqa: E402
from app.models import Project  # noqa: E402

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def find_project(value):
    try:
        project = db.session.get(Project, uuid.UUID(value))
        if project:
            return project
    except ValueError:
        pass
    found = Project.query.filter_by(name=value).order_by(Project.created_at.desc()).all()
    if not found:
        sys.exit(f"Проект «{value}» не найден.")
    if len(found) > 1:
        print(f"Проектов с именем «{value}» несколько — беру самый новый ({found[0].id}).")
    return found[0]


def main():
    parser = argparse.ArgumentParser(description="Выгрузка записей о работе проекта в CSV")
    parser.add_argument("--project", default="Crewsy Demo (ML)", help="имя или id проекта")
    parser.add_argument("--out", default="ml_data/tasks.csv", help="путь относительно папки backend")
    args = parser.parse_args()

    with create_app().app_context():
        project = find_project(args.project)
        records = work_records(project.id)
        path = args.out if os.path.isabs(args.out) else os.path.join(BACKEND_DIR, args.out)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
            writer.writeheader()
            for record in records:
                writer.writerow(record_to_row(record))
        users = len({r["user_id"] for r in records})
        print(f"Проект «{project.name}»: {len(records)} записей о работе, {users} человек -> "
              f"{os.path.relpath(path, BACKEND_DIR)}")


if __name__ == "__main__":
    main()
