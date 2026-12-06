"""Автоподбор тегов по тексту задачи (шаг 15, ML-6, раздел 4 плана).

Рекомендации работают, только если у задач есть теги, а люди их забывают. Поэтому форма задачи
подсказывает теги по названию и описанию — пользователь нажимает на подсказку, и тег добавляется.

Два источника подсказок:
  1. Модель проекта — мульти-метка: TF-IDF по словам (1–2 слова) и частям слов (3–5 букв, поэтому
     «testy», «testów» и «tests» похожи) + OneVsRest(LogisticRegression): на каждый тег — своя
     логистическая регрессия «есть тег / нет». Учится ТОЛЬКО на задачах этого проекта (раздел 6 плана):
     понимает словарь команды на любом языке. Нужны ≥ MIN_TRAIN_TASKS задач с тегами;
     тег участвует, если у него ≥ MIN_TAG_EXAMPLES задач.
  2. Словарь ключевых слов (KEYWORDS) — пока задач мало, и для тегов, которых модель ещё не знает
     (новый или редкий тег). Плюс само название тега проекта: «redis» в тексте -> #redis.

Кто решает за тег (проверено на демо-данных, см. docs/step15-api-changes.md):
  * модель — если по тегу ≥ MODEL_TRUST_EXAMPLES примеров или словарь этот тег не знает
    (команда назвала тег по-своему: #infra вместо #docker — словарь тут бесполезен);
  * иначе словарь (на малых данных он точнее неуверенной модели);
  * название тега прямо в тексте — сильный сигнал всегда.
Когда у проекта есть модель, словарь предлагает только теги, которые в проекте уже есть
(иначе он навязывал бы свои названия команде со своими).

Подсказываем максимум MAX_SUGGESTIONS тегов с уверенностью ≥ THRESHOLD; теги, которые уже стоят, — нет.
Модель обучается в памяти при первом запросе (на 1000 задач — около секунды) и переобучается,
когда в проекте стало на RETRAIN_EVERY задач с тегами больше.
"""
import re
import threading
from collections import Counter, defaultdict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.multiclass import OneVsRestClassifier
from sklearn.pipeline import FeatureUnion, make_pipeline
from sklearn.preprocessing import MultiLabelBinarizer

MIN_TRAIN_TASKS = 30
MIN_TAG_EXAMPLES = 5
MODEL_TRUST_EXAMPLES = 20
RETRAIN_EVERY = 10
MAX_SUGGESTIONS = 3
THRESHOLD = 0.4
KEYWORD_CONFIDENCE = 0.6        # одно слово из словаря
KEYWORD_STRONG = 0.8            # слово в названии задачи или несколько слов
NAME_CONFIDENCE = 0.9           # в тексте прямо написано название тега

# Общие знания о разработке (не данные проектов). «слово*» — с любым окончанием (testy, testów).
# Короткие слова, которые бывают обычными словами (польское «ci», английское «rest»), сюда не входят.
KEYWORDS = {
    "api": ["api", "endpoint*", "rest api", "restful"],
    "auth": ["auth*", "login*", "logout", "jwt", "token*", "password*", "oauth", "permission*",
             "logowan*", "hasł*", "uprawnie*", "авториз*", "логин*", "парол*", "прав доступа"],
    "ci-cd": ["ci/cd", "cicd", "pipeline*", "github actions", "deploy*", "workflow*", "lint*",
              "wdroż*", "деплой*", "пайплайн*"],
    "css": ["css", "style*", "stylesheet", "layout*", "responsive", "theme*", "flexbox", "стил*", "styl*"],
    "docker": ["docker*", "compose", "container*", "kontener*", "контейнер*"],
    "flask": ["flask", "blueprint*", "werkzeug", "jinja*"],
    "graphql": ["graphql", "resolver*"],
    "i18n": ["i18n", "translation*", "locale*", "language*", "plural*", "tłumacze*", "język*", "перевод*", "локализ*"],
    "javascript": ["javascript", "js", "typescript", "npm", "node.js"],
    "postgres": ["postgres*", "sql", "database*", "migration*", "query", "queries", "index*",
                 "baz* danych", "migracj*", "баз* данных", "миграц*"],
    "python": ["python*", "pip", "pytest", "virtualenv"],
    "react": ["react", "jsx", "hook*", "component*", "komponent*", "компонент*"],
    "redis": ["redis", "cache*", "caching", "кэш*", "кеш*"],
    "testing": ["test*", "pytest", "coverage", "flaky", "e2e", "тест*"],
    "ui": ["ui", "ux", "redesign", "icon*", "button*", "modal*", "ikon*", "przycisk*", "интерфейс*", "кнопк*"],
    "accessibility": ["accessibility", "a11y", "aria", "screen reader*", "keyboard", "contrast", "dostępnoś*", "доступност*"],
    "storybook": ["storybook", "stories"],
    "vite": ["vite", "bundl*", "hmr"],
}


def task_text(title, description):
    return f"{title or ''}\n{description or ''}"


def _pattern(words):
    parts = []
    for word in words:
        stem = re.escape(word.rstrip("*")).replace(r"\ ", r"\s+")
        parts.append(stem + (r"\w*" if word.endswith("*") else ""))
    return re.compile(r"(?<!\w)(?:" + "|".join(parts) + r")(?!\w)", re.IGNORECASE)


_KEYWORD_PATTERNS = {tag: _pattern(words) for tag, words in KEYWORDS.items()}


def keyword_scores(title, description, project_tags=()):
    """{тег: уверенность} по словарю и по названиям тегов проекта."""
    text, head = task_text(title, description), title or ""
    scores = {}
    for tag, pattern in _KEYWORD_PATTERNS.items():
        hits = pattern.findall(text)
        if hits:
            strong = len(hits) > 1 or pattern.search(head)
            scores[tag] = KEYWORD_STRONG if strong else KEYWORD_CONFIDENCE
    for tag in project_tags:
        words = [tag] + ([tag.replace("-", " ")] if "-" in tag else [])
        if _pattern(words).search(text):
            scores[tag] = max(scores.get(tag, 0.0), NAME_CONFIDENCE)
    return scores


# ============================== модель ==============================

def make_model(C=4.0):
    features = FeatureUnion([
        ("words", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=2, sublinear_tf=True)),
        ("chars", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True)),
    ])
    return make_pipeline(features, OneVsRestClassifier(LogisticRegression(C=C, max_iter=2000)))


class TagModel:
    """Обученная модель: тексты -> вероятность каждого тега."""

    def __init__(self, pipeline, binarizer, rows, examples):
        self.pipeline, self.binarizer, self.rows = pipeline, binarizer, rows
        self.tags = set(binarizer.classes_)
        self.project_tags = set(examples)                      # все теги задач, на которых учились
        # теги, за которые решает модель (см. начало файла)
        self.trusted = {t for t in self.tags if examples[t] >= MODEL_TRUST_EXAMPLES or t not in KEYWORDS}

    def predict(self, texts):
        """[текст] -> [{тег: вероятность}]."""
        probabilities = self.pipeline.predict_proba(texts)
        return [dict(zip(self.binarizer.classes_, map(float, row))) for row in probabilities]


def fit(texts, tag_lists, C=4.0):
    """Обучить на задачах с тегами. None, если задач с тегами мало или учить нечему."""
    rows = [(text, tags) for text, tags in zip(texts, tag_lists) if tags]
    counts = Counter(tag for _, tags in rows for tag in set(tags))
    known = sorted(tag for tag, n in counts.items() if n >= MIN_TAG_EXAMPLES)
    if len(rows) < MIN_TRAIN_TASKS or len(known) < 2:
        return None
    binarizer = MultiLabelBinarizer(classes=known)
    y = binarizer.fit_transform([[t for t in tags if t in known] for _, tags in rows])
    pipeline = make_model(C).fit([text for text, _ in rows], y)
    return TagModel(pipeline, binarizer, len(rows), counts)


def scores(model, title, description, project_tags=()):
    """{тег: уверенность} для текста задачи: модель + словарь по правилам из начала файла."""
    keywords = keyword_scores(title, description, project_tags)
    if model is None:
        return keywords
    known = model.project_tags | set(project_tags)
    predicted = model.predict([task_text(title, description)])[0]
    result = {tag: value for tag, value in predicted.items() if tag in model.trusted}
    for tag, value in keywords.items():
        if tag not in known:
            continue                                   # у проекта свои теги — чужие названия не навязываем
        if tag not in model.trusted or value >= NAME_CONFIDENCE:
            result[tag] = max(result.get(tag, 0.0), value)
    return result


def top_suggestions(values, exclude=(), limit=MAX_SUGGESTIONS, threshold=THRESHOLD):
    ranked = sorted(((v, t) for t, v in values.items() if t not in exclude and v >= threshold), reverse=True)
    return [(tag, value) for value, tag in ranked[:limit]]


# ============================== проект ==============================

_cache = {}
_locks = defaultdict(threading.Lock)


def project_model(project_id):
    """Модель проекта из кэша; переобучается, когда задач с тегами стало на RETRAIN_EVERY больше."""
    from sqlalchemy.orm import selectinload

    from app.models import Task, TaskTag

    key = str(project_id)
    with _locks[key]:
        tagged = Task.query.filter(Task.project_id == project_id, Task.tag_links.any()).count()
        cached = _cache.get(key)
        if cached and abs(tagged - cached[0]) < RETRAIN_EVERY:
            return cached[1]
        tasks = (Task.query.filter(Task.project_id == project_id, Task.tag_links.any())
                 .options(selectinload(Task.tag_links).joinedload(TaskTag.tag)).all())
        model = fit([task_text(t.title, t.description) for t in tasks],
                    [[link.tag.name for link in t.tag_links] for t in tasks])
        _cache[key] = (tagged, model)
        return model


def suggest(project_id, title, description, chosen=(), project_tags=()):
    """([(тег, уверенность)], источник: model | keywords) — не больше MAX_SUGGESTIONS, без уже выбранных."""
    model = project_model(project_id)
    found = top_suggestions(scores(model, title, description, project_tags), exclude=set(chosen))
    return found, ("model" if model else "keywords")


def forget(project_id):
    _cache.pop(str(project_id), None)
