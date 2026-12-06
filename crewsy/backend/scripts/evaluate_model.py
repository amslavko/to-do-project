"""Офлайн-оценка модели «сколько займёт задача» и риска опоздать (шаг 13) — цифры для диплома.

Нужен демо-проект (scripts/generate_demo_data.py). Запуск (из папки crewsy):
    docker compose exec backend python scripts/evaluate_model.py

Разбиение по времени начала работы: первые 60% — обучение, следующие 20% — калибровка σ
(разброс ошибок), последние 20% — проверка. Признаки каждой задачи считаются только по задачам,
сделанным ДО её начала (как в app/ml/model.py).

  1. Время: MAE в часах, MAE в логарифмах и доля прогнозов «не дальше чем в 1,5 раза» —
     для простых вариантов (среднее команды, среднее тега, профиль), линейной регрессии и бустинга
     (в работе модель проекта выбирает из последних двух ту, что точнее на его последних задачах).
     Плюс покрытие 80%-го интервала (должно быть около 0,8).
  2. Риск опоздать: в момент начала работы предсказываем P(не успеет к сроку) и сравниваем с тем,
     что было на самом деле: Brier score (меньше — лучше), ROC AUC и точность/полнота значка
     «риск опоздать» (P ≥ 0,5).
  3. Кривая обучения: как ошибка падает с ростом числа задач в обучении.
"""
import math
import os
import sys
from datetime import timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

from app import create_app, db  # noqa: E402
from app.ml import model as time_model  # noqa: E402
from app.ml.features import work_records  # noqa: E402
from app.models import Project, Task  # noqa: E402

Z80 = 1.2816


def survival(mu, sigma, hours):
    if hours <= 0:
        return 1.0
    return 0.5 * math.erfc((math.log(hours) - mu) / sigma / math.sqrt(2))


def time_metrics(y, mu):
    err = y - mu
    return {
        "mae_hours": float(np.mean(np.abs(np.exp(y) - np.exp(mu)))),
        "mae_log": float(np.mean(np.abs(err))),
        "within_1_5": float(np.mean(np.abs(err) <= math.log(1.5))),
    }


def risk_metrics(late, prob):
    late, prob = np.asarray(late, dtype=float), np.asarray(prob, dtype=float)
    badge = prob >= 0.5
    tp = float(np.sum(badge & (late == 1)))
    return {
        "brier": float(np.mean((prob - late) ** 2)),
        "auc": float(roc_auc_score(late, prob)) if 0 < late.sum() < len(late) else float("nan"),
        "precision": tp / badge.sum() if badge.sum() else float("nan"),
        "recall": tp / late.sum() if late.sum() else float("nan"),
    }


def predictors(X_train, y_train):
    """Имя -> функция X -> log-часы. Все обучаются только на X_train."""
    mean_all = float(np.mean(y_train))
    ridge = time_model.make_linear().fit(X_train, y_train)
    gbm = time_model.make_boosting().fit(X_train, y_train)
    return {
        "среднее по команде": lambda X: np.full(len(X), mean_all),
        "среднее тегов задачи": lambda X: X[:, 0],
        "профиль: тег + отклонение человека (уровень 2)": time_model.rule_predict,
        "линейная регрессия Ridge": ridge.predict,
        "бустинг GradientBoosting": gbm.predict,
    }


def main():
    with create_app().app_context():
        project = Project.query.filter_by(name="Crewsy Demo (ML)").order_by(Project.created_at.desc()).first()
        if project is None:
            sys.exit("Нет демо-проекта — сначала запустите scripts/generate_demo_data.py")
        records = work_records(project.id)
        due = {str(t.id): t.due_at for t in Task.query.filter_by(project_id=project.id)}

    X, y, _ = time_model.training_rows(records)
    ordered = sorted(records, key=lambda r: r["started_at"])   # тот же порядок, что у строк X
    n = len(y)
    a, b = int(n * 0.6), int(n * 0.8)
    print(f"Демо-проект: {n} записей. Обучение {a}, калибровка σ {b - a}, проверка {n - b}\n")

    # ---------- 1. время ----------
    models = predictors(X[:a], y[:a])
    print("1) Сколько займёт задача (проверка на последних 20%)")
    print(f"   {'способ':<48} {'MAE, ч':>7} {'MAE log':>8} {'≤×1,5':>6} {'80%-интервал':>13}")
    sigmas = {}
    for name, predict in models.items():
        sigma = max(0.2, float(np.std(y[a:b] - predict(X[a:b]))))
        sigmas[name] = sigma
        mu = predict(X[b:])
        m = time_metrics(y[b:], mu)
        coverage = float(np.mean(np.abs(y[b:] - mu) <= Z80 * sigma))
        print(f"   {name:<48} {m['mae_hours']:>7.1f} {m['mae_log']:>8.3f} {m['within_1_5']:>6.2f} {coverage:>13.2f}")
    print("   (≤×1,5 — доля задач, где прогноз ошибся не больше чем в полтора раза;"
          " 80%-интервал — доля задач внутри интервала, в идеале 0,80)")

    # ---------- 2. риск опоздать ----------
    rows = []
    for i in range(b, n):
        record = ordered[i]
        deadline = due.get(record["task_id"])
        if deadline is None:
            continue
        if deadline.tzinfo is None:
            deadline = deadline.replace(tzinfo=timezone.utc)
        left = (deadline - record["started_at"]).total_seconds() / 3600
        rows.append((i, left, 1 if record["done_at"] > deadline else 0))
    late = [r[2] for r in rows]
    print(f"\n2) Риск опоздать — прогноз в момент начала работы ({len(rows)} задач со сроком, "
          f"опоздали {sum(late)} = {np.mean(late):.0%})")
    print(f"   {'способ':<48} {'Brier':>6} {'AUC':>6} {'точность':>9} {'полнота':>8}")
    base_rate = float(np.mean([r[2] for r in rows]))
    m = risk_metrics(late, [base_rate] * len(rows))
    print(f"   {'одна вероятность для всех (доля опозданий)':<48} {m['brier']:>6.3f} {'0.50':>6} {'—':>9} {'—':>8}")
    for name in ("среднее тегов задачи", "профиль: тег + отклонение человека (уровень 2)",
                 "линейная регрессия Ridge", "бустинг GradientBoosting"):
        mu = models[name](X[[r[0] for r in rows]])
        prob = [1.0 if left <= 0 else survival(m_, sigmas[name], left) for m_, (_, left, _) in zip(mu, rows)]
        m = risk_metrics(late, prob)
        print(f"   {name:<48} {m['brier']:>6.3f} {m['auc']:>6.2f} {m['precision']:>9.2f} {m['recall']:>8.2f}")
    print("   (Brier — средний квадрат ошибки вероятности, меньше — лучше; AUC 0,5 — угадывание, 1 — идеально;\n"
          "    точность/полнота — для значка «риск опоздать», который показываем при P ≥ 0,5)")

    # ---------- 3. кривая обучения ----------
    print("\n3) Кривая обучения: MAE(log) на тех же последних 20% при разном объёме обучения")
    print(f"   {'задач в обучении':>17} {'профиль':>8} {'линейная':>9} {'бустинг':>8}")
    rule = time_metrics(y[b:], time_model.rule_predict(X[b:]))["mae_log"]
    for size in (40, 100, 200, 400, b):
        start = b - size
        linear = time_model.make_linear().fit(X[start:b], y[start:b]).predict(X[b:])
        gbm = time_model.make_boosting().fit(X[start:b], y[start:b]).predict(X[b:])
        print(f"   {size:>17} {rule:>8.3f} {time_metrics(y[b:], linear)['mae_log']:>9.3f}"
              f" {time_metrics(y[b:], gbm)['mae_log']:>8.3f}")
    print("   (профиль от объёма обучения не зависит: он считается по всей истории до задачи)")


if __name__ == "__main__":
    main()
