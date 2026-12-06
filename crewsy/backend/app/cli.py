"""Команды для разработчиков: `flask ml ...` (шаг 13).

    docker compose exec backend flask ml train                 обучить модели всех проектов
    docker compose exec backend flask ml train --project <id>  обучить модель одного проекта
"""
import uuid

import click
from flask.cli import AppGroup

ml_cli = AppGroup("ml", help="Модели рекомендаций (шаг 13).")


@ml_cli.command("train")
@click.option("--project", "project_id", default=None, help="id проекта (по умолчанию — все)")
def train_command(project_id):
    """Обучить модель «сколько займёт задача»."""
    from app import db
    from app.ml.model import MIN_TRAIN_ROWS, train
    from app.models import Project

    if project_id:
        try:
            project = db.session.get(Project, uuid.UUID(project_id))
        except ValueError:
            raise click.ClickException(f"Неверный id проекта: {project_id}")
        if project is None:
            raise click.ClickException(f"Проект {project_id} не найден")
        projects = [project]
    else:
        projects = Project.query.order_by(Project.created_at).all()
    for project in projects:
        bundle = train(project.id)
        if bundle is None:
            click.echo(f"{project.name}: мало сделанных задач (нужно ≥ {MIN_TRAIN_ROWS}) — работает правило профиля")
            continue
        m = bundle["metrics"]
        others = ", ".join(f"{k} {v:.3f}" for k, v in m["candidates_mae_log"].items())
        click.echo(f"{project.name}: модель {bundle['kind']}, обучено на {bundle['rows']} записях; "
                   f"проверка на {m['test_rows']}: MAE {m['mae_hours']:.1f} ч, MAE(log) {m['mae_log']:.3f} "
                   f"(кандидаты: {others}; правило профиля {m['rule_mae_log']:.3f}), σ = {bundle['sigma']:.2f}")
