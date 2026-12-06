"""Симуляция: что даёт место «прокачай навык» в рекомендациях (шаг 14, ML-5) — цифры для диплома.

Запуск (из папки crewsy; база не нужна, но код рекомендаций берётся настоящий — app/ml/recommend.py):
    docker compose exec backend python scripts/simulate_exploration.py

Мир. 10 человек, 8 тегов. У каждого скрытые навыки: 2 сильных тега (вдвое быстрее), 2 слабых (×1,8),
остальные около 1. Сначала каждый сделал по 6 задач с двумя «привычными» тегами — и привычные теги
НЕ обязательно сильные (как в жизни: человек делает то, с чего начал). Первые задачи с новым тегом
на 50% дольше, после ~6 задач время равно навыку (обучение, как в generate_demo_data.py).

Ход. По очереди каждый человек открывает рекомендации (5 из 15 случайных свободных задач) и берёт
первую; если в списке есть «прокачай навык» — берёт её с вероятностью 25%. Профиль навыков
пересчитывается после каждой задачи. 800 задач (по 80 на человека), 20 повторов с разными seed.

Сравниваем:
  * только навыки — без места на исследование (жадная стратегия);
  * случайная новая задача — на последнем месте случайная несрочная задача с новым тегом;
  * Thompson sampling — наш вариант (recommend.explore_pick);
  * оракул — знает настоящие навыки и всегда берёт лучшую задачу (недостижимый ориентир).

Метрики:
  * время — среднее (время задачи / обычное время её тегов): 100% — как средний человек;
    за всю симуляцию и за последнюю четверть (когда исследование уже «окупилось» или нет);
  * точность профиля — Спирмен между оценкой навыка и настоящим навыком по всем парам «человек × тег»;
  * найдено сильных сторон — доля настоящих сильных тегов, по которым человек сделал ≥ 3 задач;
  * покрытие — сколько в среднем людей умеют каждый тег (≥ 3 задач): чем больше, тем меньше команда
    зависит от одного человека.
"""
import argparse
import math
import os
import random
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from statistics import mean
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ml import recommend as rec  # noqa: E402

TAG_HOURS = {"api": 6, "flask": 8, "docker": 5, "redis": 7, "postgres": 10, "auth": 12, "testing": 4, "ci-cd": 9}
TAGS = sorted(TAG_HOURS)
PEOPLE = 10
ROUNDS = 800
POOL = 15
LIMIT = 5
ACCEPT_EXPLORE = 0.25
LEARNING, LEARNING_TASKS = 0.5, 6
NOISE = 0.35
START_TASKS = 6
SEEDS = 20
PRIOR = 3.0
START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def spearman(xs, ys):
    def ranks(values):
        order = sorted(range(len(values)), key=lambda i: values[i])
        result = [0.0] * len(values)
        for rank, i in enumerate(order):
            result[i] = rank
        return result
    rx, ry = ranks(xs), ranks(ys)
    mx, my = mean(rx), mean(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    var = math.sqrt(sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry))
    return cov / var if var else 0.0


class World:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        self.skill = []
        for _ in range(PEOPLE):
            tags = TAGS[:]
            self.rng.shuffle(tags)
            person = {t: math.exp(self.rng.gauss(0, 0.15)) for t in TAGS}
            for t in tags[:2]:
                person[t] *= 0.5
            for t in tags[2:4]:
                person[t] *= 1.8
            self.skill.append(person)
        self.comfort = [self.rng.sample(TAGS, 2) for _ in range(PEOPLE)]
        self.task_counter = 0

    def task(self):
        self.task_counter += 1
        tags = self.rng.sample(TAGS, self.rng.choice((1, 1, 2)))
        return SimpleNamespace(id=self.task_counter, tags=tags, priority="medium", due_at=None,
                               created_at=START + timedelta(minutes=self.task_counter))

    def base_hours(self, tags):
        return math.exp(mean(math.log(TAG_HOURS[t]) for t in tags))

    def hours(self, person, tags, done_counts, rng):
        factor = math.exp(mean(math.log(self.skill[person][t]
                                        * (1 + LEARNING * max(0.0, 1 - done_counts[(person, t)] / LEARNING_TASKS)))
                               for t in tags))
        return self.base_hours(tags) * factor * math.exp(rng.gauss(0, NOISE))


class Profiles:
    """Упрощённый профиль навыков (как skills.py: отклонение от обычного времени тега, сглаживание k=3)."""

    def __init__(self):
        self.tag_sum, self.tag_n = defaultdict(float), defaultdict(int)
        self.res_sum, self.res_n = defaultdict(float), defaultdict(int)

    def add(self, person, tags, hours):
        value = math.log(hours)
        base = mean(self.tag_sum[t] / self.tag_n[t] if self.tag_n[t] else value for t in tags)
        for t in tags:
            self.res_sum[(person, t)] += value - base
            self.res_n[(person, t)] += 1
            self.tag_sum[t] += value
            self.tag_n[t] += 1

    def skill(self, person, tag):
        return self.res_sum[(person, tag)] / (self.res_n[(person, tag)] + PRIOR)

    def profile(self, person):
        return {t: {"tasks": self.res_n[(person, t)], "skill": self.skill(person, t),
                    "median_hours": 0.0, "team_median_hours": 0.0}
                for t in TAGS if self.res_n[(person, t)]}


def choose(strategy, world, person, pool, profiles, rng):
    candidates = [(task, task.tags) for task in pool]
    if strategy == "оракул (знает настоящие навыки)":
        return min(pool, key=lambda task: mean(math.log(world.skill[person][t]) for t in task.tags))
    profile = profiles.profile(person)
    if strategy == "только навыки (без исследования)":
        items = rec.recommend(candidates, profile, None, LIMIT, explore=False)
    elif strategy == "Thompson sampling (наш вариант)":
        items = rec.recommend(candidates, profile, None, LIMIT, rng=rng)
    else:                                   # случайная несрочная задача с новым тегом на последнем месте
        items = rec.recommend(candidates, profile, None, len(pool), explore=False)
        new = [item for item in items[LIMIT - 1:]
               if any(profile.get(t, {}).get("tasks", 0) < rec.EXPLORE_NEW_TASKS for t in item[0].tags)]
        items = items[:LIMIT - 1] + ([(rng.choice(new)[0], 0, {"kind": "explore"})] if new else items[LIMIT - 1:LIMIT])
    last = items[-1]
    if last[2]["kind"] == "explore" and rng.random() < ACCEPT_EXPLORE:
        return last[0]
    return items[0][0]


def run(strategy, seed):
    world = World(seed)
    rng = random.Random(seed * 7919 + 1)
    profiles, done = Profiles(), defaultdict(int)
    for person in range(PEOPLE):                        # стартовая история: только привычные теги
        for i in range(START_TASKS * 2):
            tags = [world.comfort[person][i % 2]]
            hours = world.hours(person, tags, done, rng)
            profiles.add(person, tags, hours)
            done[(person, tags[0])] += 1
    ratios = []
    for step in range(ROUNDS):
        person = step % PEOPLE
        pool = [world.task() for _ in range(POOL)]
        task = choose(strategy, world, person, pool, profiles, rng)
        hours = world.hours(person, task.tags, done, rng)
        ratios.append(hours / world.base_hours(task.tags))
        profiles.add(person, task.tags, hours)
        for t in task.tags:
            done[(person, t)] += 1

    est, real, strong, found = [], [], 0, 0
    for person in range(PEOPLE):
        for t in TAGS:
            est.append(profiles.skill(person, t))
            real.append(math.log(world.skill[person][t]))
            if world.skill[person][t] <= 0.6:
                strong += 1
                found += done[(person, t)] >= 3
    coverage = mean(sum(1 for p in range(PEOPLE) if done[(p, t)] >= 3) for t in TAGS)
    tail = ratios[int(ROUNDS * 0.75):]
    return {"all": mean(ratios), "tail": mean(tail), "rho": spearman(est, real),
            "found": found / strong, "coverage": coverage}


def main():
    global ROUNDS, ACCEPT_EXPLORE
    parser = argparse.ArgumentParser(description="Симуляция места «прокачай навык» (шаг 14)")
    parser.add_argument("--rounds", type=int, default=ROUNDS, help="сколько задач сделает команда")
    parser.add_argument("--accept", type=float, default=ACCEPT_EXPLORE,
                        help="с какой вероятностью человек берёт «прокачай навык»")
    args = parser.parse_args()
    ROUNDS, ACCEPT_EXPLORE = args.rounds, args.accept
    strategies = ["только навыки (без исследования)", "случайная новая задача",
                  "Thompson sampling (наш вариант)", "оракул (знает настоящие навыки)"]
    print(f"Симуляция: {PEOPLE} человек, {len(TAGS)} тегов, {ROUNDS} задач, {SEEDS} повторов; "
          f"«прокачай навык» берут с вероятностью {ACCEPT_EXPLORE:.0%}\n")
    print(f"{'стратегия':<36} {'время, всё':>11} {'время, конец':>13} {'точность ρ':>11} "
          f"{'сильные найдены':>16} {'покрытие':>9}")
    for strategy in strategies:
        results = [run(strategy, seed) for seed in range(SEEDS)]
        avg = {key: mean(r[key] for r in results) for key in results[0]}
        print(f"{strategy:<36} {avg['all']:>10.0%} {avg['tail']:>13.0%} {avg['rho']:>11.2f} "
              f"{avg['found']:>16.0%} {avg['coverage']:>9.1f}")
    print("\nвремя — относительно обычного времени тегов задачи (меньше — лучше);"
          " покрытие — сколько человек в среднем умеют каждый тег (≥ 3 задач)")


if __name__ == "__main__":
    main()
