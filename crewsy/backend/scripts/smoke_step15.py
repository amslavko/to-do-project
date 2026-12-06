"""Шаг 15 (ML-6): подсказки тегов по тексту задачи.

Запуск:
    docker compose exec backend python scripts/smoke_step15.py

Две части: словарь и модель (без базы) и API — сначала маленький проект (словарь),
потом проект, где накопились задачи с тегами (модель выучила теги команды).
"""
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.ml import tagging  # noqa: E402

BASE = os.getenv("API_URL", "http://localhost:5000")
failures = []


def check(name, condition, details=None):
    print(("PASS  " if condition else "FAIL  ") + name)
    if not condition:
        failures.append(name)
        if details is not None:
            print("      получили:", details)


# ============================== словарь и модель ==============================

print("--- словарь")
words = tagging.keyword_scores
check("«Dockerfile for search» -> #docker (слово в названии — сильнее)",
      words("Dockerfile for search", "").get("docker") == tagging.KEYWORD_STRONG, words("Dockerfile for search", ""))
check("по-польски: «Naprawić testy logowania» -> #testing и #auth",
      {"testing", "auth"} <= set(words("Naprawić testy logowania", "")), words("Naprawić testy logowania", ""))
check("обычные слова не путаются с тегами: польское «ci», английское «rest»",
      words("Dam ci znać", "the rest of the page") == {}, words("Dam ci znać", "the rest of the page"))
check("название тега проекта прямо в тексте -> этот тег с высокой уверенностью",
      words("Fix billing page", "", ["billing"]).get("billing") == tagging.NAME_CONFIDENCE)

print("--- модель")
texts, tags = [], []
for i in range(20):
    texts.append(f"Terraform module for service {i}")
    tags.append(["infra"])
    texts.append(f"Invoice export for customer {i}")
    tags.append(["billing"])
check("мало задач с тегами (< MIN_TRAIN_TASKS) -> модели нет, работает словарь",
      tagging.fit(texts[:tagging.MIN_TRAIN_TASKS - 1], tags[:tagging.MIN_TRAIN_TASKS - 1]) is None)
model = tagging.fit(texts, tags)
check("модель выучила теги команды, которых нет в словаре (#infra, #billing)",
      model is not None and model.tags == {"infra", "billing"} and model.trusted == {"infra", "billing"},
      model and (model.tags, model.trusted))
found = tagging.top_suggestions(tagging.scores(model, "Terraform state for reports", "", ["infra", "billing"]))
check("«Terraform state for reports» -> #infra", [t for t, _ in found] == ["infra"], found)
found = tagging.top_suggestions(tagging.scores(model, "Dockerfile for invoices", "", ["infra", "billing"]))
check("у проекта своя модель -> словарь не навязывает чужое название (#docker)",
      "docker" not in [t for t, _ in found], found)


# ============================== API ==============================

def call(method, path, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    path = urllib.parse.quote(path, safe="/?&=%,:+-_.~")
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            raw, status = resp.read(), resp.status
    except urllib.error.HTTPError as err:
        raw, status = err.read(), err.code
    try:
        return status, (json.loads(raw) if raw else None)
    except ValueError:                      # не JSON (обычно 500 — смотри docker compose logs backend)
        return status, {"error": "не JSON", "body": raw[:200].decode(errors="replace")}


def register(prefix):
    suffix = uuid.uuid4().hex[:8]
    status, data = call("POST", "/api/auth/register", {
        "username": f"{prefix}_{suffix}", "email": f"{prefix}_{suffix}@example.com", "password": "123456"})
    if status != 200:
        sys.exit(f"Не удалось зарегистрироваться ({status}): {data}\nПроверьте, что бэкенд запущен.")
    return data["token"]


def must(status_expected, method, path, body=None, token=None):
    status, data = call(method, path, body, token)
    if status != status_expected:
        sys.exit(f"Подготовка сценария сломалась: {method} {path} -> {status}, ждали {status_expected}: {data}")
    return data


owner = register("owner")
stranger = register("stranger")
pid = must(201, "POST", "/api/projects/", {"name": "Step15 smoke"}, owner)["id"]
suggest = f"/api/projects/{pid}/tags/suggest"

print("--- маленький проект: словарь")
status, res = call("POST", suggest, {"title": "Dockerfile for api", "description": "JWT login cache in Redis"}, owner)
names = [s["tag"] for s in res["suggestions"]] if status == 200 else []
check("подсказки по словарю (source = keywords), не больше 3",
      status == 200 and res["source"] == "keywords" and "docker" in names and len(names) <= 3, res)
status, res = call("POST", suggest, {"title": "Dockerfile for api", "tags": ["#Docker"]}, owner)
check("уже выбранный тег (в любом написании) не подсказывается",
      status == 200 and "docker" not in [s["tag"] for s in res["suggestions"]], res)
status, res = call("POST", suggest, {"title": "  ", "description": ""}, owner)
check("пустой текст -> пустой список", status == 200 and res["suggestions"] == [], res)
status, _ = call("POST", suggest, {"title": "x" * 256}, owner)
check("слишком длинное название -> 400", status == 400)
status, _ = call("POST", suggest, {"title": "Dockerfile", "tags": "docker"}, owner)
check("tags не список -> 400", status == 400)
status, _ = call("POST", suggest, {"title": "Dockerfile"}, stranger)
check("не участник проекта -> 404", status == 404)

print("--- проект с историей: модель")
for i in range(18):
    must(201, "POST", f"/api/projects/{pid}/tasks", {"title": f"Terraform module for service {i}", "tags": ["infra"]}, owner)
    must(201, "POST", f"/api/projects/{pid}/tasks", {"title": f"Invoice export for customer {i}", "tags": ["billing"]}, owner)
status, res = call("POST", suggest, {"title": "Terraform state for reports"}, owner)
check("задач с тегами стало много -> модель переобучилась (source = model) и подсказывает #infra",
      status == 200 and res["source"] == "model" and [s["tag"] for s in res["suggestions"]][:1] == ["infra"], res)
check("уверенность — число от 0 до 1",
      status == 200 and all(0 <= s["confidence"] <= 1 for s in res["suggestions"]), res)

must(200, "DELETE", f"/api/projects/{pid}", None, owner)
print()
if failures:
    print(f"ПРОВАЛЕНО: {len(failures)} проверок")
    sys.exit(1)
print("ВСЁ В ПОРЯДКЕ")
