"""Рекомендации задач (шаг 12, ML-3, уровни 1–2 плана).

Кандидаты — свободные задачи (статус todo, без исполнителя), которые человек видит.
Оценка задачи для человека:

    score = совпадение навыков + 0.25 × опыт + 0.3 × срочность

  * совпадение навыков — среднее (−навык) по тегам задачи: чем быстрее человек делает такие
    задачи по сравнению с командой, тем выше. Тег, с которым человек не работал, даёт 0;
  * опыт — среднее min(1, задач с тегом / 5): человеку проще взять то, что он уже делал;
  * срочность — приоритет + близкий или прошедший срок.

Если у человека ещё нет истории (новичок) — остаётся только срочность: это уровень 1,
«просто свободные задачи по приоритету и сроку».

У каждой рекомендации есть причина (reason) — фронтенд показывает её текстом:
  * skill      — «по #docker вы быстрее команды»: tag, tasks, median_hours, team_median_hours
  * urgent     — «высокий приоритет / скоро срок»: priority, due_at
  * experience — «вы уже сделали N задач с #tag»: tag, tasks
  * free       — просто свободная задача
(в таком порядке: берётся первая подходящая)

Исследование (шаг 14, ML-5, уровень 4 плана). Если всегда давать только то, что человек уже умеет,
он ничему новому не научится, а оценки по новым тегам никогда не уточнятся. Поэтому, если у человека
есть профиль и показываем ≥ 3 задач, ПОСЛЕДНЕЕ место отдаём задаче с тегом, по которому у него
меньше EXPLORE_NEW_TASKS сделанных задач:
  * explore    — «прокачай навык»: tag (самый новый для человека тег задачи), tasks (сколько уже сделал)
Задачу для этого места выбирает Thompson sampling: навык по каждому тегу — не одно число, а
нормальное распределение (среднее — оценка профиля, разброс тем больше, чем меньше задач):
  разброс = EXPLORE_SIGMA / sqrt(задач + 3)
Из распределений берём случайные значения и выбираем задачу, где «случайный» навык лучше всего.
Так чаще предлагаются теги, где мало данных И первые результаты неплохие, а теги, по которым
уже видно, что человеку они не даются, предлагаются всё реже. Срочные задачи для учёбы не предлагаем.
Случайность зависит от человека и дня (rng), чтобы список не менялся при каждом обновлении страницы.
"""
import random
from datetime import timezone

URGENCY_WEIGHT = 0.3             # срочность важна, но не должна заглушать навыки
PRIORITY_URGENCY = {"low": 0.0, "medium": 0.15, "high": 0.35, "critical": 0.6}
SKILL_REASON_MIN = 0.1          # навык хотя бы ~10% быстрее команды
SKILL_REASON_TASKS = 2          # ... и минимум 2 сделанные задачи с этим тегом
SKILL_MATCH_MIN = 0.05          # ... и задача в целом «моя» (другие её теги не перевешивают)
EXPERIENCE_REASON_TASKS = 3

EXPLORE_NEW_TASKS = 3           # тег «новый» для человека, пока с ним сделано меньше 3 задач
EXPLORE_MIN_LIMIT = 3           # место на исследование — только если показываем хотя бы 3 задачи
EXPLORE_MAX_URGENCY = 0.35      # на срочных задачах не учатся (high/critical или срок ≤ 2 дней)
EXPLORE_SIGMA = 0.6             # разброс времени одной задачи (в логарифмах), как DEFAULT_SIGMA в model.py
PRIOR_STRENGTH = 3.0            # как в профиле навыков (skills.py)


def _utc(dt):
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def urgency(task, now):
    value = PRIORITY_URGENCY.get(task.priority, 0.15)
    due = _utc(task.due_at)
    if due is not None:
        days_left = (due - now).total_seconds() / 86400
        if days_left < 0:
            value += 0.6
        elif days_left <= 2:
            value += 0.4
        elif days_left <= 7:
            value += 0.2
    return value


def score_task(task, tags, profile, now, model_match=None):
    """(score, reason) задачи для человека с профилем profile ({tag: {...}} или {}).
    model_match — совпадение по модели времени (шаг 13): насколько быстрее «обычного» человек
    сделает эту задачу, в логарифмах. Если задано — заменяет совпадение по профилю."""
    match, experience, best = 0.0, 0.0, None
    if tags:
        matches = []
        for tag in tags:
            cell = profile.get(tag)
            value = -cell["skill"] if cell else 0.0
            matches.append(value)
            experience += min(1.0, (cell["tasks"] if cell else 0) / 5)
            if cell and cell["tasks"] >= SKILL_REASON_TASKS and value >= SKILL_REASON_MIN:
                if best is None or value > best[0]:
                    best = (value, tag, cell)
        match = sum(matches) / len(matches)
        experience /= len(tags)
    if model_match is not None:
        match = model_match
    urgent = urgency(task, now)
    score = match + 0.25 * experience + URGENCY_WEIGHT * urgent

    # причина — то, что действительно подняло задачу: навык (если задача в целом «моя»),
    # потом срочность, потом опыт
    known = [(profile[t]["tasks"], t) for t in tags if t in profile]
    top = max(known) if known else None
    if best is not None and match >= SKILL_MATCH_MIN:
        _, tag, cell = best
        reason = {"kind": "skill", "tag": tag, "tasks": cell["tasks"],
                  "median_hours": cell["median_hours"], "team_median_hours": cell["team_median_hours"]}
    elif urgent >= 0.35:
        reason = {"kind": "urgent", "priority": task.priority,
                  "due_at": _utc(task.due_at).isoformat() if task.due_at else None}
    elif top and top[0] >= EXPERIENCE_REASON_TASKS:
        reason = {"kind": "experience", "tag": top[1], "tasks": top[0]}
    else:
        reason = {"kind": "free"}
    return score, reason


def explore_pick(scored, profile, now, rng):
    """Задача для места «прокачай навык» из scored [(task, score, reason, tags)] или None.
    Кандидаты — несрочные задачи, где есть «новый» для человека тег; выбор — Thompson sampling."""
    best = None
    for task, score, _, tags in scored:
        new = [t for t in tags if profile.get(t, {}).get("tasks", 0) < EXPLORE_NEW_TASKS]
        if not new or urgency(task, now) >= EXPLORE_MAX_URGENCY:
            continue
        sampled = 0.0
        for tag in tags:
            cell = profile.get(tag)
            n, mean = (cell["tasks"], -cell["skill"]) if cell else (0, 0.0)
            sampled += rng.gauss(mean, EXPLORE_SIGMA / (n + PRIOR_STRENGTH) ** 0.5)
        sampled /= len(tags)
        if best is None or sampled > best[0]:
            tag = min(new, key=lambda t: (profile.get(t, {}).get("tasks", 0), t))
            reason = {"kind": "explore", "tag": tag, "tasks": profile.get(tag, {}).get("tasks", 0)}
            best = (sampled, (task, score, reason))
    return best[1] if best else None


def recommend(candidates, profile, now, limit=5, rng=None, explore=True):
    """candidates: [(task, [теги])] -> [(task, score, reason)], лучшие сначала.
    При равной оценке — сначала более старая задача (дольше ждёт).
    explore=True и есть профиль -> последнее место — задача «прокачай навык» (если такая нашлась)."""
    scored = []
    for task, tags in candidates:
        score, reason = score_task(task, tags, profile, now)
        scored.append((task, score, reason, tags))
    scored.sort(key=lambda item: (-item[1], _utc(item[0].created_at)))
    result = [item[:3] for item in scored[:limit]]
    if not explore or not profile or limit < EXPLORE_MIN_LIMIT:
        return result
    pick = explore_pick(scored[limit - 1:], profile, now, rng or random.Random(0))
    if pick is not None:
        result = result[:limit - 1] + [pick]
    return result
