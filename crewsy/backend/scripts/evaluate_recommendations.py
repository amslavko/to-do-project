"""Офлайн-оценка профиля навыков и рекомендаций (шаг 12, раздел 5 плана) — цифры для диплома.

Нужен демо-проект (scripts/generate_demo_data.py) и файл ml_data/demo_truth.json со скрытыми навыками.
Запуск (из папки crewsy):
    docker compose exec backend python scripts/evaluate_recommendations.py

Что проверяем:
  1. Профиль навыков против скрытых навыков — корреляция Спирмена по парам «человек × тег»
     (у нас: со сглаживанием и затуханием; для сравнения — простая медиана и без сглаживания).
  2. Рекомендации на разбиении по времени: учимся на первых 80% задач, затем для каждого человека
     ранжируем ВСЕ задачи его группы из последних 20% и смотрим, попали ли в топ-10 те,
     которые он действительно взял и сделал быстрее медианы команды.
     Сравниваем со случайным порядком, «сначала срочные» и «сначала знакомые теги».
     Шаг 13: вариант, где совпадение навыков считает модель времени — насколько быстрее
     «обычного участника» (без истории) человек сделает задачу по прогнозу.
"""
import json
import math
import os
import random
import sys
from collections import defaultdict
from statistics import mean, median
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, db  # noqa: E402
from app.ml import model as time_model  # noqa: E402
from app.ml import skills as skills_module  # noqa: E402
from app.ml.features import work_records  # noqa: E402
from app.ml.recommend import URGENCY_WEIGHT, score_task, urgency  # noqa: E402
from app.models import Project, Task  # noqa: E402

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRUTH_PATH = os.path.join(BACKEND_DIR, "ml_data", "demo_truth.json")
K = 10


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


def profile_vs_truth(records, truth, min_tasks):
    """Спирмен между оценкой навыка и скрытым навыком для трёх способов оценки."""
    def compare(profiles):
        est, real = [], []
        for user_id, tags in profiles.items():
            username = names[user_id]
            for tag, cell in tags.items():
                if cell["tasks"] >= min_tasks and tag in truth.get(username, {}):
                    est.append(cell["skill"])
                    real.append(math.log(truth[username][tag]))
        return spearman(est, real), len(est)

    names = {r["user_id"]: r["username"] for r in records}
    results = {}
    results["наш профиль (сглаживание k=3, затухание 90 дней)"] = compare(skills_module.build_profiles(records)[0])

    saved = skills_module.PRIOR_STRENGTH, skills_module.HALF_LIFE_DAYS
    skills_module.PRIOR_STRENGTH, skills_module.HALF_LIFE_DAYS = 0.0, 10 ** 9
    results["без сглаживания и затухания"] = compare(skills_module.build_profiles(records)[0])
    skills_module.PRIOR_STRENGTH, skills_module.HALF_LIFE_DAYS = saved

    # простая медиана: время человека по тегу / медиана тега
    by_tag = defaultdict(list)
    for r in records:
        for t in r["tags"]:
            by_tag[t].append(r["duration_hours"])
    tag_median = {t: median(v) for t, v in by_tag.items()}
    ratios = defaultdict(list)
    for r in records:
        for t in r["tags"]:
            ratios[(r["user_id"], t)].append(math.log(max(0.25, r["duration_hours"]) / tag_median[t]))
    naive = defaultdict(dict)
    for (user_id, t), values in ratios.items():
        naive[user_id][t] = {"tasks": len(values), "skill": median(values)}
    results["простая медиана"] = compare(naive)
    return results


def ndcg(ranked, relevant, k):
    dcg = sum(1 / math.log2(i + 2) for i, item in enumerate(ranked[:k]) if item in relevant)
    ideal = sum(1 / math.log2(i + 2) for i in range(min(k, len(relevant))))
    return dcg / ideal if ideal else 0.0


def ranking_eval(records, tasks_by_id, seed=7):
    records = sorted(records, key=lambda r: r["done_at"])
    cutoff = records[int(len(records) * 0.8)]["started_at"]
    train = [r for r in records if r["done_at"] < cutoff]
    test = [r for r in records if r["started_at"] >= cutoff]
    profiles, _ = skills_module.build_profiles(train, now=cutoff)
    # модель времени (шаг 13), обученная только на обучающей части
    _, _, history = time_model.training_rows(train)
    predictor = time_model.Predictor(history, time_model.fit(train))

    # «быстрее медианы команды» — по медианам тегов на обучающей части
    by_tag = defaultdict(list)
    for r in train:
        for t in r["tags"]:
            by_tag[t].append(r["duration_hours"])
    tag_median = {t: median(v) for t, v in by_tag.items()}

    def fast(r):
        known = [tag_median[t] for t in r["tags"] if t in tag_median]
        return bool(known) and r["duration_hours"] < mean(known)

    candidates_by_group = defaultdict(dict)
    for r in test:
        candidates_by_group[r["group_id"]][r["task_id"]] = r["tags"]
    groups_of = defaultdict(set)
    for r in records:
        groups_of[r["user_id"]].add(r["group_id"])

    rng = random.Random(seed)
    scores = defaultdict(lambda: defaultdict(list))
    users = 0
    for user_id in sorted(groups_of):
        relevant = {r["task_id"] for r in test if r["user_id"] == user_id and fast(r)}
        if len(relevant) < 2:
            continue
        users += 1
        candidates = {}
        for group_id in groups_of[user_id]:
            candidates.update(candidates_by_group[group_id])
        profile = profiles.get(user_id, {})

        task = lambda tid: tasks_by_id[tid]  # noqa: E731

        def by(key):
            # при равной оценке — более старая задача (как в recommend), чтобы цифры не зависели от случайных id
            return sorted(candidates, key=lambda tid: (-key(tid), task(tid).created_at))

        order = sorted(candidates, key=lambda tid: task(tid).created_at)
        rows = [(user_id, candidates[tid], task(tid).priority, 0) for tid in order]
        mine = predictor.predict_log(rows)
        typical = predictor.predict_log([(None, tags, priority, 0) for _, tags, priority, _ in rows])
        model_match = {tid: float(t - m) for tid, t, m in zip(order, typical, mine)}
        rankings = {
            "наши рекомендации (навык + опыт)": by(lambda tid: score_task(task(tid), candidates[tid], profile, cutoff)[0]
                                                   - URGENCY_WEIGHT * urgency(task(tid), cutoff)),
            "модель времени + опыт (шаг 13)": by(lambda tid: score_task(task(tid), candidates[tid], profile, cutoff,
                                                                     model_match[tid])[0]
                                                 - URGENCY_WEIGHT * urgency(task(tid), cutoff)),
            "сначала знакомые теги (только опыт)": by(lambda tid: sum(profile.get(t, {}).get("tasks", 0)
                                                                     for t in candidates[tid])),
            "сначала срочные": by(lambda tid: urgency(task(tid), cutoff)),
        }
        # случайный порядок — среднее по 50 перемешиваниям, чтобы цифра не зависела от везения
        rankings.update({("случайный порядок", i): rng.sample(order, len(order)) for i in range(50)})
        random_metrics = defaultdict(list)
        for name, ranked in rankings.items():
            top = ranked[:K]
            values = {"precision": sum(1 for tid in top if tid in relevant) / K,
                      "ndcg": ndcg(ranked, relevant, K),
                      "hit": 1.0 if any(tid in relevant for tid in top) else 0.0}
            for metric, value in values.items():
                (random_metrics[metric] if isinstance(name, tuple) else scores[name][metric]).append(value)
        for metric, values in random_metrics.items():
            scores["случайный порядок (среднее из 50)"][metric].append(mean(values))
    return {name: {m: mean(v) for m, v in metric.items()} for name, metric in scores.items()}, users, len(train), len(test)


def main():
    if not os.path.exists(TRUTH_PATH):
        sys.exit("Нет ml_data/demo_truth.json — сначала запустите scripts/generate_demo_data.py")
    truth_file = json.load(open(TRUTH_PATH, encoding="utf-8"))
    with create_app().app_context():
        project = db.session.get(Project, truth_file["project_id"])
        if project is None:
            sys.exit("Демо-проект из demo_truth.json не найден — перезапустите generate_demo_data.py")
        records = work_records(project.id)
        tasks_by_id = {str(t.id): SimpleNamespace(priority=t.priority, due_at=t.due_at, created_at=t.created_at)
                       for t in Task.query.filter_by(project_id=project.id)}

    print(f"Демо-проект: {len(records)} записей о работе\n")
    print("1) Профиль навыков против скрытых навыков (Спирмен, 1 = идеально, 0 = случайно)")
    print("   пары «человек × тег», где человек сделал хотя бы 3 задачи с тегом:")
    for name, (rho, n) in profile_vs_truth(records, truth_file["skills"], 3).items():
        print(f"      {name:<50} ρ = {rho:.2f}   (пар: {n})")

    results, users, n_train, n_test = ranking_eval(records, tasks_by_id)
    print(f"\n2) Рекомендации: обучение на {n_train} записях, проверка на {n_test}, людей: {users}")
    print(f"   «попадание» = задача, которую человек взял и сделал быстрее медианы команды; топ-{K}")
    print(f"   {'способ':<40} {'precision@10':>13} {'NDCG@10':>9} {'hit@10':>8}")
    for name, m in results.items():
        print(f"   {name:<40} {m['precision']:>13.2f} {m['ndcg']:>9.2f} {m['hit']:>8.2f}")


if __name__ == "__main__":
    main()
