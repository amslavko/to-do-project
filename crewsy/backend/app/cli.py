"""Команды для разработчиков: `flask ml ...` (шаги 13–14).

    docker compose exec backend flask ml train                 обучить модели всех проектов
    docker compose exec backend flask ml train --project <id>  обучить модель одного проекта
    docker compose exec backend flask ml stats [--project <id>] как работают рекомендации (журнал показов)
"""
import uuid

import click
from flask.cli import AppGroup

ml_cli = AppGroup("ml", help="Модели рекомендаций (шаг 13).")


def _projects(project_id):
    from app import db
    from app.models import Project

    if not project_id:
        return Project.query.order_by(Project.created_at).all()
    try:
        project = db.session.get(Project, uuid.UUID(project_id))
    except ValueError:
        raise click.ClickException(f"Неверный id проекта: {project_id}")
    if project is None:
        raise click.ClickException(f"Проект {project_id} не найден")
    return [project]


@ml_cli.command("train")
@click.option("--project", "project_id", default=None, help="id проекта (по умолчанию — все)")
def train_command(project_id):
    """Обучить модель «сколько займёт задача»."""
    from app.ml.model import MIN_TRAIN_ROWS, train

    projects = _projects(project_id)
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


@ml_cli.command("stats")
@click.option("--project", "project_id", default=None, help="id проекта (по умолчанию — все)")
def stats_command(project_id):
    """Журнал показов: сколько рекомендаций приняли и как потом сделали задачи — по причинам."""
    from app.ml.impressions import MIN_USERS_FOR_STATS, stats

    for project in _projects(project_id):
        result = stats(project.id)
        if not result:
            continue
        click.echo(f"{project.name}")
        click.echo(f"   {'причина':<11} {'предложено':>10} {'людей':>6} {'взяли':>6} {'доля':>6} {'сделали':>8} {'быстрее команды':>16}")
        for reason in sorted(result, key=lambda r: (r == "всего", r)):
            m = result[reason]
            if m.get("hidden"):
                click.echo(f"   {reason:<11} {m['offers']:>10} {m['users']:>6}   (меньше {MIN_USERS_FOR_STATS} человек — не показываем)")
                continue
            faster = "—" if m["faster_share"] is None else f"{m['faster_share']:.0%}"
            click.echo(f"   {reason:<11} {m['offers']:>10} {m['users']:>6} {m['taken']:>6} {m['rate']:>6.0%} {m['done']:>8} {faster:>16}")
