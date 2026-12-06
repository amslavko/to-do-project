"""Модель «сколько займёт задача» (шаг 13, ML-4, уровень 3 плана).

Предсказывает логарифм времени работы (часы) для пары «человек × задача».

Признаки (считаются ТОЛЬКО по истории до начала задачи — без подглядывания в будущее):
  base_log        — среднее по тегам задачи: обычное log-время задач с этим тегом в команде
  user_tag_resid  — насколько этот человек обычно быстрее/медленнее команды по этим тегам (сглажено)
  user_tag_exp    — опыт: log(1 + сколько задач с этими тегами он уже сделал)
  user_resid      — насколько человек вообще быстрее/медленнее команды (сглажено)
  unknown_tags    — доля тегов, которых команда ещё не видела
  n_tags, priority, workload (сколько задач у него уже в работе)

Модель — одна из двух (scikit-learn): линейная регрессия (Ridge) или GradientBoostingRegressor.
Какая — решает проверка по времени: обе учатся на первых 80% задач проекта, побеждает та,
что точнее на последних 20% (на демо-данных это линейная регрессия, см. docs/step13-api-changes.md).
Пока сделанных задач мало (< MIN_TRAIN_ROWS), работает простое правило: base_log + user_tag_resid
(это уровень 2 — профиль навыков).
Неопределённость σ (в логарифмах) берётся из проверки на последних 20% задач — из неё считается
вероятность опоздать: время считаем логнормальным, P(не успеет) = P(T > прошло + осталось | T > прошло).

Модели хранятся по проекту в ml_data/models/<project_id>.joblib (в git не попадают),
обучаются командой `flask ml train` и сами, когда накопилось RETRAIN_EVERY новых сделанных задач.
"""
import heapq
import json
import math
import os
import threading
from collections import defaultdict
from datetime import datetime, timezone

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge

from app.ml.features import work_records

MODEL_VERSION = 3
MIN_TRAIN_ROWS = 40
RETRAIN_EVERY = 20
PRIOR_STRENGTH = 3.0
MIN_HOURS = 0.25
DEFAULT_SIGMA = 0.6
PRIOR_HOURS = 8.0          # «обычная задача — рабочий день», пока данных нет
PRIORITY_RANK = {"low": 0, "medium": 1, "high": 2, "critical": 3}
FEATURES = ["base_log", "user_tag_resid", "user_tag_exp", "user_resid", "unknown_tags",
            "n_tags", "priority", "workload"]
MODELS_DIR = os.getenv("ML_MODELS_DIR") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ml_data", "models")


def target(hours):
    return math.log(max(MIN_HOURS, hours))


# ============================== история -> признаки ==============================

class History:
    """Накопленная история команды: средние по тегам и отклонения людей. Добавляем задачи по одной.
    Средние сглаживаются (как профиль навыков): общее — к PRIOR_HOURS, тега — к общему, с силой
    PRIOR_STRENGTH задач. Иначе в новом проекте одна задача, закрытая сразу после создания,
    сделала бы прогноз для всех задач «15 минут»."""

    def __init__(self):
        self.total, self.count = 0.0, 0
        self.tag_sum, self.tag_n = defaultdict(float), defaultdict(int)
        self.ut_sum, self.ut_n = defaultdict(float), defaultdict(int)     # (user, tag)
        self.u_sum, self.u_n = defaultdict(float), defaultdict(int)

    def global_mean(self):
        return (self.total + PRIOR_STRENGTH * math.log(PRIOR_HOURS)) / (self.count + PRIOR_STRENGTH)

    def tag_mean(self, tag):
        return (self.tag_sum[tag] + PRIOR_STRENGTH * self.global_mean()) / (self.tag_n[tag] + PRIOR_STRENGTH)

    def base_log(self, tags):
        if not tags:
            return self.global_mean()
        return sum(self.tag_mean(t) for t in tags) / len(tags)

    def add(self, record):
        value = target(record["duration_hours"])
        residual = value - self.base_log(record["tags"])
        user = record["user_id"]
        for tag in record["tags"]:
            self.ut_sum[(user, tag)] += residual
            self.ut_n[(user, tag)] += 1
            self.tag_sum[tag] += value
            self.tag_n[tag] += 1
        self.u_sum[user] += residual
        self.u_n[user] += 1
        self.total += value
        self.count += 1

    def features(self, user_id, tags, priority, workload):
        tags = list(tags)
        if tags:
            resid = sum(self.ut_sum[(user_id, t)] / (self.ut_n[(user_id, t)] + PRIOR_STRENGTH) for t in tags) / len(tags)
            exp = sum(math.log1p(self.ut_n[(user_id, t)]) for t in tags) / len(tags)
            unknown = sum(1 for t in tags if not self.tag_n[t]) / len(tags)
        else:
            resid, exp, unknown = 0.0, 0.0, 1.0
        return [
            self.base_log(tags), resid, exp,
            self.u_sum[user_id] / (self.u_n[user_id] + PRIOR_STRENGTH),
            unknown, len(tags), PRIORITY_RANK.get(priority, 1), workload,
        ]


def training_rows(records):
    """records -> (X, y, history по всем записям). Строка задачи считается по истории ДО её начала."""
    ordered = sorted(records, key=lambda r: r["started_at"])
    pending = [(r["done_at"], i, r) for i, r in enumerate(ordered)]
    heapq.heapify(pending)
    history = History()
    X, y = [], []
    for record in ordered:
        while pending and pending[0][0] <= record["started_at"]:
            history.add(heapq.heappop(pending)[2])
        X.append(history.features(record["user_id"], record["tags"], record["priority"], record["workload"]))
        y.append(target(record["duration_hours"]))
    while pending:
        history.add(heapq.heappop(pending)[2])
    return np.array(X, dtype=float), np.array(y, dtype=float), history


# ============================== модели ==============================

def make_linear():
    return Ridge(alpha=1.0)


def make_boosting():
    return GradientBoostingRegressor(n_estimators=250, max_depth=3, learning_rate=0.04,
                                     subsample=0.8, min_samples_leaf=10, loss="huber", random_state=0)


CANDIDATES = {"linear": make_linear, "boosting": make_boosting}


def rule_predict(X):
    """Уровень 2 без обучения: обычное время тегов + отклонение человека по этим тегам."""
    X = np.asarray(X, dtype=float)
    return X[:, 0] + X[:, 1]


def fit(records):
    """Обучить модель на записях проекта. Возвращает bundle (модель + метаданные) или None, если данных мало.
    Проверка по времени: обе модели-кандидата учатся на первых 80% задач, меряем на последних 20%.
    Побеждает та, у которой меньше ошибка; её ошибки дают σ и метрики. Затем она переобучается на всех данных."""
    X, y, _ = training_rows(records)
    if len(y) < MIN_TRAIN_ROWS:
        return None
    split = int(len(y) * 0.8)
    errors = {kind: y[split:] - make().fit(X[:split], y[:split]).predict(X[split:])
              for kind, make in CANDIDATES.items()}
    kind = min(errors, key=lambda k: np.mean(np.abs(errors[k])))
    best = errors[kind]
    rule_errors = y[split:] - rule_predict(X[split:])
    hours = np.exp(y[split:])
    return {
        "version": MODEL_VERSION,
        "kind": kind,
        "model": CANDIDATES[kind]().fit(X, y),
        "sigma": float(max(0.2, np.std(best))),
        "rows": int(len(y)),
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "mae_hours": float(np.mean(np.abs(hours - np.exp(y[split:] - best)))),
            "mae_log": float(np.mean(np.abs(best))),
            "candidates_mae_log": {k: float(np.mean(np.abs(e))) for k, e in errors.items()},
            "rule_mae_log": float(np.mean(np.abs(rule_errors))),
            "test_rows": int(len(y) - split),
        },
    }


def _path(project_id):
    return os.path.join(MODELS_DIR, f"{project_id}.joblib")


def save(project_id, bundle):
    os.makedirs(MODELS_DIR, exist_ok=True)
    joblib.dump(bundle, _path(project_id))
    meta = {k: v for k, v in bundle.items() if k != "model"}
    with open(os.path.join(MODELS_DIR, f"{project_id}.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)


def load(project_id):
    try:
        bundle = joblib.load(_path(project_id))
    except (FileNotFoundError, EOFError, ValueError):
        return None
    return bundle if bundle.get("version") == MODEL_VERSION else None


def forget(project_id):
    """Удалить модель проекта (проект удалён)."""
    key = str(project_id)
    _cache.pop(key, None)
    for ext in ("joblib", "json"):
        try:
            os.remove(os.path.join(MODELS_DIR, f"{key}.{ext}"))
        except FileNotFoundError:
            pass


def train(project_id):
    """Обучить и сохранить модель проекта. Возвращает bundle или None (мало данных)."""
    bundle = fit(work_records(project_id))
    if bundle is not None:
        save(project_id, bundle)
    return bundle


# ============================== предсказания ==============================

class Predictor:
    """История проекта + модель (если есть). Всё, что нужно для прогнозов на сервере."""

    def __init__(self, history, bundle):
        self.history = history
        self.bundle = bundle
        self.sigma = bundle["sigma"] if bundle else DEFAULT_SIGMA
        self.source = "model" if bundle else "profile"

    def predict_log(self, rows):
        """rows: [(user_id, tags, priority, workload)] -> np.array log-часов."""
        if not rows:
            return np.array([])
        X = np.array([self.history.features(*row) for row in rows], dtype=float)
        if self.bundle:
            return self.bundle["model"].predict(X)
        return rule_predict(X)

    def base_log(self, tags):
        return self.history.base_log(tags)

    def interval(self, mu, z=1.2816):
        """80% интервал в часах."""
        return math.exp(mu - z * self.sigma), math.exp(mu + z * self.sigma)

    def late_probability(self, mu, elapsed_hours, left_hours):
        """P(T > прошло + осталось | T > прошло), T ~ логнормальное(mu, σ)."""
        if left_hours <= 0:
            return 1.0

        def survival(hours):
            if hours <= 0:
                return 1.0
            z = (math.log(hours) - mu) / self.sigma
            return 0.5 * math.erfc(z / math.sqrt(2))

        alive = survival(elapsed_hours)
        return min(1.0, survival(elapsed_hours + left_hours) / alive) if alive > 1e-9 else 1.0


_cache = {}
_locks = defaultdict(threading.Lock)


def predictor(project_id, signature):
    """Predictor проекта с кэшем по signature (см. skills.project_signature).
    Если модели нет или накопилось RETRAIN_EVERY новых записей — переобучает (если данных хватает)."""
    key = str(project_id)
    cached = _cache.get(key)
    if cached and cached[0] == signature:
        return cached[1]
    with _locks[key]:
        cached = _cache.get(key)
        if cached and cached[0] == signature:
            return cached[1]
        records = work_records(project_id)
        _, _, history = training_rows(records)
        bundle = load(key)
        stale = bundle is None or len(records) - bundle["rows"] >= RETRAIN_EVERY
        if stale and len(records) >= MIN_TRAIN_ROWS:
            bundle = fit(records)
            save(key, bundle)
        result = Predictor(history, bundle)
        _cache[key] = (signature, result)
        return result
