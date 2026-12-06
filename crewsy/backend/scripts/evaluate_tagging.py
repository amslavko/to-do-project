"""Офлайн-оценка автоподбора тегов (шаг 15, раздел 5 плана) — цифры для диплома.

Нужен демо-проект (scripts/generate_demo_data.py). Запуск (из папки crewsy):
    docker compose exec backend python scripts/evaluate_tagging.py

Задачи с тегами по времени создания: первые 80% — обучение, последние 20% — проверка.
Для каждой проверочной задачи способ ранжирует теги; сравниваем с настоящими тегами задачи:
  * P@3 / R@3 — точность и полнота трёх лучших тегов (без порога);
  * с порогом, как на сайте (не больше 3 тегов с уверенностью ≥ tagging.THRESHOLD): точность, полнота,
    F1 и доля задач, где есть хотя бы одна подсказка.
Режимы:
  * название + описание;
  * только название (в жизни описание часто пустое, а подсказки нужны уже при вводе названия);
  * теги названы по-своему: те же задачи, но команда зовёт #docker «#infra», #postgres «#db» и т. д. —
    так проверяем, что будет, когда названия тегов не совпадают со словарём.
Порог выбран на валидации (последние 20% обучающей части) — таблица в конце.
"""
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from app.ml import tagging  # noqa: E402
from app.models import Project, Task  # noqa: E402

RENAME = {"api": "endpoints", "auth": "security", "ci-cd": "devops", "css": "styling", "docker": "infra",
          "flask": "backend-core", "postgres": "db", "redis": "caching", "python": "backend-code", "testing": "qa",
          "react": "frontend-core", "ui": "look", "javascript": "frontend-code", "vite": "tooling",
          "i18n": "localization", "accessibility": "a11y-team"}
MODES = {"название + описание": (False, False), "только название": (True, False),
         "теги названы по-своему": (False, True)}


def at_k(rankings, truth, k=3):
    p = r = 0.0
    for ranked, real in zip(rankings, truth):
        top = [tag for tag, _ in sorted(ranked.items(), key=lambda item: -item[1])[:k]]
        hits = len(set(top) & real)
        p += hits / k
        r += hits / len(real)
    return p / len(truth), r / len(truth)


def thresholded(rankings, truth, threshold=tagging.THRESHOLD):
    tp = fp = fn = covered = 0
    for values, real in zip(rankings, truth):
        chosen = {tag for tag, _ in tagging.top_suggestions(values, threshold=threshold)}
        covered += bool(chosen)
        tp += len(chosen & real)
        fp += len(chosen - real)
        fn += len(real - chosen)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "covered": covered / len(truth)}


def prepare(rows, title_only, rename):
    return [(t, "" if title_only else d, [RENAME.get(x, x) if rename else x for x in tags]) for _, t, d, tags in rows]


def methods(train):
    """Имя -> функция(title, description) -> {тег: оценка}. Всё — только по обучающим задачам."""
    popular = Counter(tag for *_, tags in train for tag in tags)
    project_tags = sorted(popular)
    model = tagging.fit([tagging.task_text(t, d) for t, d, _ in train], [tags for *_, tags in train])
    keyword = lambda t, d: tagging.keyword_scores(t, d, project_tags)  # noqa: E731
    return {
        "самые частые теги проекта": lambda t, d: {tag: n / len(train) for tag, n in popular.most_common(10)},
        "название тега есть в тексте": lambda t, d: {k: v for k, v in keyword(t, d).items()
                                                     if v >= tagging.NAME_CONFIDENCE},
        "словарь + названия тегов": keyword,
        "только модель (TF-IDF + LogReg)": lambda t, d: model.predict([tagging.task_text(t, d)])[0] if model else {},
        "модель + словарь (наш вариант)": lambda t, d: tagging.scores(model, t, d, project_tags),
    }, model


def run(data, train_slice, test_slice):
    train, test = data[train_slice], data[test_slice]
    found, model = methods(train)
    truth = [set(tags) for *_, tags in test]
    return {name: [method(t, d) for t, d, _ in test] for name, method in found.items()}, truth, model


def main():
    with create_app().app_context():
        project = Project.query.filter_by(name="Crewsy Demo (ML)").order_by(Project.created_at.desc()).first()
        if project is None:
            sys.exit("Нет демо-проекта — сначала запустите scripts/generate_demo_data.py")
        tasks = Task.query.filter(Task.project_id == project.id, Task.tag_links.any()).all()
        rows = sorted((t.created_at, t.title, t.description or "", [link.tag.name for link in t.tag_links])
                      for t in tasks)
    split = int(len(rows) * 0.8)
    print(f"Демо-проект: {len(rows)} задач с тегами; обучение {split}, проверка {len(rows) - split}; "
          f"порог {tagging.THRESHOLD}, не больше {tagging.MAX_SUGGESTIONS} подсказок")

    for mode, (title_only, rename) in MODES.items():
        data = prepare(rows, title_only, rename)
        rankings, truth, model = run(data, slice(0, split), slice(split, None))
        print(f"\n=== {mode} (модель знает {len(model.tags)} тегов, решает за {len(model.trusted)})")
        print(f"   {'способ':<34} {'P@3':>5} {'R@3':>5} | {'точность':>9} {'полнота':>8} {'F1':>5} {'с подсказкой':>13}")
        for name, ranked in rankings.items():
            (p3, r3), m = at_k(ranked, truth), thresholded(ranked, truth)
            print(f"   {name:<34} {p3:>5.2f} {r3:>5.2f} | {m['precision']:>9.2f} {m['recall']:>8.2f}"
                  f" {m['f1']:>5.2f} {m['covered']:>13.0%}")

    print("\nКривая обучения: F1 с порогом на тех же последних 20%, обучение — последние N задач перед ними")
    print(f"   {'задач':>6} | {'словарь':>8} {'модель':>7} {'наш':>5} | {'(теги по-своему) словарь':>25} {'модель':>7} {'наш':>5}")
    for size in (30, 60, 150, 300, split):
        line = []
        for rename in (False, True):
            data = prepare(rows, False, rename)
            rankings, truth, _ = run(data, slice(split - size, split), slice(split, None))
            line += [thresholded(rankings[name], truth)["f1"] for name in
                     ("словарь + названия тегов", "только модель (TF-IDF + LogReg)", "модель + словарь (наш вариант)")]
        print(f"   {size:>6} | {line[0]:>8.2f} {line[1]:>7.2f} {line[2]:>5.2f} | {line[3]:>25.2f} {line[4]:>7.2f} {line[5]:>5.2f}")

    print("\nВыбор порога на валидации (обучение — первые 80% обучающей части, проверка — её последние 20%):")
    cut = int(split * 0.8)
    thresholds = (0.2, 0.3, 0.4, 0.5, 0.6)
    print(f"   {'режим':<26} " + " ".join(f"{th:>5}" for th in thresholds))
    for mode, (title_only, rename) in MODES.items():
        rankings, truth, _ = run(prepare(rows, title_only, rename), slice(0, cut), slice(cut, split))
        ours = rankings["модель + словарь (наш вариант)"]
        print(f"   {mode:<26} " + " ".join(f"{thresholded(ours, truth, th)['f1']:>5.2f}" for th in thresholds))


if __name__ == "__main__":
    main()
