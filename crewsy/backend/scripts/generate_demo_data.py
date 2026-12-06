"""Генератор тестовых данных для рекомендаций (шаг 11, ML-2).

Создаёт проект «Crewsy Demo (ML)»: две группы (Backend, Frontend), 12 «виртуальных» людей
и ~1000 задач с хештегами за последние полгода — с историей статусов, исполнителями, сроками.

Главное: у каждого человека есть СКРЫТЫЙ навык по каждому тегу — множитель времени
(0.5 = делает вдвое быстрее команды, 2 = вдвое медленнее). Люди чаще берут задачи, в которых
сильны, время задачи = базовое время тегов × навык × обучение × шум (новичок в теге медленнее,
с опытом время приближается к навыку). Настоящие навыки сохраняются в
ml_data/demo_truth.json — по ним потом проверяем, умеет ли система их «найти» (см. раздел 5 плана).

Запуск (из папки crewsy):
    docker compose exec backend python scripts/generate_demo_data.py --owner-email ваш@email
    --owner-email  чей это проект (аккаунт должен существовать) — так вы увидите его на сайте;
                   без него владельцем станет demo_lead
    --tasks 1000   сколько задач сделать, --open 40 — сколько свободных задач оставить,
    --seed 42      одинаковый seed — одинаковые данные
Плюс 5 свободных задач с новыми для команды тегами (#graphql, #storybook) — для места
«прокачай навык» (шаг 14); на историю и все проверки шагов 11–13 они не влияют.
Повторный запуск удаляет старый демо-проект этого владельца и создаёт заново.
Демо-аккаунты: <имя>@demo.crewsy.test, пароль demo1234 (только для локальной разработки).
"""
import argparse
import json
import math
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import median

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash  # noqa: E402

from app import create_app, db  # noqa: E402
from app.ml import model as time_model  # noqa: E402
from app.ml.features import work_records  # noqa: E402
from app.models import (  # noqa: E402
    User, Project, ProjectMember, Group, GroupMember, GroupRole,
    Task, TaskAssignee, TaskStatusEvent, Tag, TaskTag,
)
from app.permissions import create_default_project_roles, create_default_group_roles, CREATOR_ROLE_NAME  # noqa: E402

PROJECT_NAME = "Crewsy Demo (ML)"
DEMO_PASSWORD = "demo1234"
TRUTH_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ml_data", "demo_truth.json")

# базовое время тега (часы календарного времени) для «среднего» человека
TAG_HOURS = {
    "Backend": {"python": 14, "flask": 18, "api": 26, "docker": 16, "postgres": 22,
                "auth": 30, "testing": 14, "ci-cd": 20, "redis": 12},
    "Frontend": {"react": 22, "css": 10, "ui": 16, "javascript": 14, "testing": 14,
                 "api": 18, "vite": 8, "i18n": 10, "accessibility": 20},
}
PEOPLE = {
    "Backend": ["anna", "bartek", "celina", "dawid", "ewa", "filip", "gosia"],
    "Frontend": ["hubert", "iga", "jan", "kasia", "leon"],
}
LEARNING, LEARNING_TASKS = 0.5, 6      # первая задача с тегом на 50% дольше, после ~6 задач почти навык
# шаг 14: команда начинает новую технологию — свободные задачи с тегом, которого ещё никто не делал
# (на них появляется место «прокачай навык» в рекомендациях)
NEW_TECH = {
    "Backend": ("graphql", [("GraphQL schema for tasks", ["api"]), ("GraphQL resolver for comments", []),
                            ("Try GraphQL subscriptions for the board", [])]),
    "Frontend": ("storybook", [("Storybook stories for task card", ["react"]), ("Set up Storybook", [])]),
}
PRIORITIES = [("low", 0.2, 1.15), ("medium", 0.45, 1.0), ("high", 0.25, 0.9), ("critical", 0.1, 0.8)]

# фразы для названий/описаний: текст связан с тегами (пригодится для автотегов в шаге 15)
PHRASES = {
    "python": ["Refactor Python module", "Add type hints", "Python helper for", "Clean up Python utils in"],
    "flask": ["New Flask blueprint for", "Flask error handler for", "Move Flask config of", "Flask route for"],
    "api": ["REST endpoint for", "API pagination for", "Validate API payload of", "Document API of"],
    "docker": ["Dockerfile for", "docker-compose service for", "Shrink Docker image of", "Container healthcheck for"],
    "postgres": ["Postgres index for", "SQL migration for", "Optimize query of", "Database constraint for"],
    "auth": ["JWT refresh for", "Permission check in", "Login rate limit for", "Password reset for"],
    "testing": ["Unit tests for", "Integration tests for", "Fix flaky test in", "Test coverage of"],
    "ci-cd": ["CI pipeline step for", "GitHub Actions job for", "Deploy script for", "Lint check in CI for"],
    "redis": ["Redis cache for", "Session store in Redis for", "Rate limiter with Redis for", "Cache invalidation of"],
    "react": ["React component for", "React hook for", "Split React state of", "React page for"],
    "css": ["CSS layout of", "Fix CSS overflow in", "Dark theme styles for", "Responsive CSS for"],
    "ui": ["UI redesign of", "Empty state UI for", "UI polish of", "New icons in"],
    "javascript": ["JavaScript util for", "Debounce input in", "Date formatting in", "Refactor JS logic of"],
    "vite": ["Vite config for", "Vite proxy for", "Speed up Vite build of", "Env variables in Vite for"],
    "i18n": ["Translations for", "Russian locale for", "Plural forms in", "Missing i18n keys in"],
    "accessibility": ["Keyboard navigation in", "ARIA labels for", "Screen reader support in", "Contrast fixes in"],
}
COMPONENTS = ["task board", "comments", "login page", "user profile", "notifications", "groups",
              "search", "reports", "settings", "invites", "dashboard", "roles editor"]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--owner-email", help="владелец демо-проекта (существующий аккаунт)")
    p.add_argument("--tasks", type=int, default=1000)
    p.add_argument("--open", type=int, default=40, help="свободных задач (без исполнителя)")
    p.add_argument("--days", type=int, default=180, help="за сколько дней история")
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args()


def get_or_create_user(name):
    email = f"{name}@demo.crewsy.test"
    user = User.query.filter_by(email=email).first()
    if user is None:
        user = User(username=f"demo_{name}", email=email, password_hash=generate_password_hash(DEMO_PASSWORD))
        db.session.add(user)
    return user


def hidden_skills(rng, people, tags):
    """{имя: {тег: множитель}}. У каждого 2 сильных тега и 1–2 слабых."""
    skills = {}
    for name in people:
        factors = {tag: math.exp(rng.gauss(0, 0.3)) for tag in tags}
        shuffled = rng.sample(tags, len(tags))
        for tag in shuffled[:2]:
            factors[tag] *= 0.45
        for tag in shuffled[2:2 + rng.choice([1, 2])]:
            factors[tag] *= 1.9
        skills[name] = {tag: round(min(4.0, max(0.2, f)), 3) for tag, f in factors.items()}
    return skills


def geomean(values):
    return math.exp(sum(math.log(v) for v in values) / len(values))


def pick_priority(rng):
    roll, acc = rng.random(), 0.0
    for name, weight, factor in PRIORITIES:
        acc += weight
        if roll <= acc:
            return name, factor
    return PRIORITIES[-1][0], PRIORITIES[-1][2]


def make_text(rng, tags):
    component = rng.choice(COMPONENTS)
    title = f"{rng.choice(PHRASES[tags[0]])} {component}"
    parts = [rng.choice(PHRASES[tag]).lower() + " " + component for tag in tags]
    if rng.random() < 0.15:                           # немного шума: слова чужого тега
        parts.append(rng.choice(PHRASES[rng.choice(list(PHRASES))]).lower() + " " + rng.choice(COMPONENTS))
    return title, "Scope: " + "; ".join(parts) + "."


def spearman(xs, ys):
    def ranks(values):
        order = sorted(range(len(values)), key=lambda i: values[i])
        result = [0.0] * len(values)
        i = 0
        while i < len(order):
            j = i
            while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
                j += 1
            for k in range(i, j + 1):
                result[order[k]] = (i + j) / 2
            i = j + 1
        return result
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    var = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return cov / var if var else 0.0


def generate(args):
    rng = random.Random(args.seed)
    now = datetime.now(timezone.utc).replace(microsecond=0)

    # --- владелец и старый демо-проект
    if args.owner_email:
        owner = User.query.filter_by(email=args.owner_email.strip().lower()).first()
        if owner is None:
            sys.exit(f"Нет аккаунта {args.owner_email} — сначала зарегистрируйтесь на сайте.")
    else:
        owner = get_or_create_user("lead")
        db.session.flush()
    for old in Project.query.filter_by(name=PROJECT_NAME, owner_id=owner.id).all():
        time_model.forget(old.id)                          # модель времени старого проекта (шаг 13)
        db.session.delete(old)
    db.session.flush()

    # --- проект, роли, группы, люди
    project = Project(name=PROJECT_NAME, owner_id=owner.id, created_at=now - timedelta(days=args.days + 7))
    db.session.add(project)
    project_roles = create_default_project_roles(project)
    db.session.add(ProjectMember(project=project, user=owner, role=project_roles[CREATOR_ROLE_NAME]))

    groups, members, skills = {}, {}, {}
    for group_name, tag_hours in TAG_HOURS.items():
        group = Group(project=project, created_by=owner.id, name=group_name)
        db.session.add(group)
        roles = create_default_group_roles(group)
        developer = GroupRole(group=group, name="Developer",
                              permissions=["task.view_all", "task.complete", "comment.write"])
        db.session.add(developer)
        db.session.add(GroupMember(group=group, user=owner, role=roles["Admin"]))
        groups[group_name] = group
        members[group_name] = []
        group_skills = hidden_skills(rng, PEOPLE[group_name], list(tag_hours))
        for name in PEOPLE[group_name]:
            user = get_or_create_user(name)
            db.session.add(ProjectMember(project=project, user=user, role=project_roles["Member"]))
            db.session.add(GroupMember(group=group, user=user, role=developer))
            members[group_name].append((name, user))
            skills[user.username if user.username else f"demo_{name}"] = group_skills[name]
    db.session.flush()

    tag_objects = {}

    def tag(name):
        if name not in tag_objects:
            tag_objects[name] = Tag(project_id=project.id, name=name, created_at=project.created_at)
            db.session.add(tag_objects[name])
        return tag_objects[name]

    def event(task, user, from_status, to_status, at):
        db.session.add(TaskStatusEvent(task=task, user_id=user.id if user else None,
                                       from_status=from_status, to_status=to_status, created_at=at))

    stats = defaultdict(int)
    total = args.tasks + args.open
    # задачи идут по времени, чтобы люди «учились»: опыт копится от старых задач к новым
    closed_times = sorted(now - timedelta(hours=rng.uniform(0, args.days * 24)) for _ in range(args.tasks))
    experience = defaultdict(int)                      # (человек, тег) -> сколько таких задач уже сделал
    for index in range(total):
        group_name = rng.choice(["Backend"] * 3 + ["Frontend"] * 2)
        tag_hours = TAG_HOURS[group_name]
        tags = rng.sample(list(tag_hours), rng.choices([1, 2, 3], weights=[50, 35, 15])[0])
        priority, priority_factor = pick_priority(rng)
        is_open = index >= args.tasks
        if is_open:
            created = now - timedelta(hours=rng.uniform(2, 14 * 24))
        else:
            created = closed_times[index]
        base = sum(tag_hours[t] for t in tags) / len(tags) * (1 + 0.25 * (len(tags) - 1))
        title, description = make_text(rng, tags)
        task = Task(project=project, group_id=groups[group_name].id, created_by=owner.id,
                    title=title, description=description, priority=priority, status="todo",
                    created_at=created)
        if rng.random() < 0.6:
            task.due_at = (now + timedelta(days=rng.uniform(1, 14)) if is_open      # у свободных срок впереди
                           else created + timedelta(hours=base * rng.uniform(1.0, 2.5)))
        db.session.add(task)
        for name in tags:
            task.tag_links.append(TaskTag(tag=tag(name)))
        event(task, owner, None, "todo", created)
        if is_open:
            stats["open"] += 1
            continue

        # кто возьмёт: чаще тот, кто силён в этих тегах; иногда — случайный человек
        people = members[group_name]
        if rng.random() < 0.25:
            chosen = [rng.choice(people)]
        else:
            weights = [(1 / geomean([skills[u.username][t] for t in tags])) ** 2 for _, u in people]
            chosen = [rng.choices(people, weights=weights)[0]]
        if rng.random() < 0.1:
            other = rng.choice([p for p in people if p is not chosen[0]])
            chosen.append(other)
        _, worker = chosen[0]
        skill = geomean([skills[worker.username][t] for t in tags])
        if len(chosen) > 1:
            skill *= 0.8                                   # вдвоём немного быстрее

        assigned = created + timedelta(hours=rng.uniform(0, 24))
        if assigned >= now:
            continue                                       # ещё никто не успел взять
        for _, user in chosen:
            db.session.add(TaskAssignee(task=task, user_id=user.id, assigned_at=assigned))
        started = assigned + timedelta(hours=rng.uniform(0, 12))
        # обучение: новичок в теге медленнее (×1.5), с опытом время приближается к его навыку
        learning = geomean([1 + LEARNING * math.exp(-experience[(worker.username, t)] / LEARNING_TASKS) for t in tags])
        duration = base * skill * learning * priority_factor * math.exp(rng.gauss(0, 0.35))
        done = started + timedelta(hours=duration)

        moved_to_progress = rng.random() < 0.85             # 15% забывают нажать «В работу»
        if started >= now:
            continue
        if moved_to_progress:
            event(task, worker, "todo", "in_progress", started)
            task.status = "in_progress"
        if done >= now:
            stats["in_progress"] += 1
            task.status = "in_progress"
            if not moved_to_progress:
                event(task, worker, "todo", "in_progress", started)
            continue
        event(task, worker, task.status, "done", done)
        task.status, task.completed_at = "done", done
        # переоткрытие: чаще у тех, кто в этих тегах слабее
        if rng.random() < min(0.4, 0.06 * skill):
            reopened = done + timedelta(hours=rng.uniform(2, 24))
            fixed = reopened + timedelta(hours=duration * rng.uniform(0.2, 0.5))
            if fixed < now:
                event(task, owner, "done", "in_progress", reopened)
                event(task, worker, "in_progress", "done", fixed)
                task.completed_at = fixed
                stats["reopened"] += 1
        stats["done"] += 1
        for _, user in chosen:
            for t in tags:
                experience[(user.username, t)] += 1

    # новая технология (шаг 14). Отдельный генератор случайных чисел: история выше от этого не меняется
    extra = random.Random(args.seed + 14)
    for group_name, (new_tag, items) in NEW_TECH.items():
        for title, more_tags in items:
            created = now - timedelta(hours=extra.uniform(2, 72))
            task = Task(project=project, group_id=groups[group_name].id, created_by=owner.id, title=title,
                        description=f"The team starts using {new_tag}: first task, a good one to learn on.",
                        priority=extra.choice(["low", "medium"]), status="todo", created_at=created)
            db.session.add(task)
            for name in [new_tag] + more_tags:
                task.tag_links.append(TaskTag(tag=tag(name)))
            event(task, owner, None, "todo", created)
            stats["open"] += 1

    db.session.commit()
    return project, owner, skills, stats


def check(project, skills):
    """Видны ли скрытые навыки в данных: оценка «человек × тег» против настоящего навыка."""
    records = work_records(project.id)
    by_tag = defaultdict(list)
    for r in records:
        for t in r["tags"]:
            by_tag[t].append(r["duration_hours"])
    tag_median = {t: median(v) for t, v in by_tag.items()}
    ratios = defaultdict(list)
    for r in records:
        for t in r["tags"]:
            ratios[(r["username"], t)].append(r["duration_hours"] / tag_median[t])
    estimated, truth = [], []
    for (user, t), values in ratios.items():
        if len(values) >= 3 and t in skills.get(user, {}):
            estimated.append(median(values))
            truth.append(skills[user][t])
    rho = spearman(estimated, truth) if len(truth) > 2 else 0.0
    return records, len(truth), rho


def main():
    args = parse_args()
    app = create_app()
    with app.app_context():
        project, owner, skills, stats = generate(args)
        records, pairs, rho = check(project, skills)

        os.makedirs(os.path.dirname(TRUTH_PATH), exist_ok=True)
        with open(TRUTH_PATH, "w", encoding="utf-8") as f:
            json.dump({"project_id": str(project.id), "seed": args.seed, "tag_hours": TAG_HOURS,
                       "skills": skills}, f, ensure_ascii=False, indent=2)

        reopen_rate = sum(1 for r in records if r["reopen_count"]) / max(1, len(records))
        overdue_rate = sum(1 for r in records if r["overdue"]) / max(1, len(records))
        print(f"Проект: {PROJECT_NAME} ({project.id}), владелец: {owner.username}")
        print(f"Задачи: сделано {stats['done']}, в работе {stats['in_progress']}, свободных {stats['open']}"
              f", переоткрыто {stats['reopened']}")
        print(f"Записей о работе: {len(records)}; переоткрытий {reopen_rate:.0%}, опозданий {overdue_rate:.0%}")
        print(f"Проверка: по {pairs} парам «человек × тег» корреляция Спирмена между простой оценкой "
              f"и скрытым навыком = {rho:.2f}")
        print(f"Скрытые навыки сохранены в {os.path.relpath(TRUTH_PATH)}")
        print(f"Демо-аккаунты: <имя>@demo.crewsy.test / {DEMO_PASSWORD}")


if __name__ == "__main__":
    main()
