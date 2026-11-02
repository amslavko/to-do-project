"""Общие утилиты для всех роутов: единый формат ошибок и разбор JSON."""
from flask import request
from marshmallow import ValidationError


class ApiError(Exception):
    """Бросаем из любого места роута — create_app() превратит в {"error": ...} + статус."""

    def __init__(self, message, status=400, **extra):
        super().__init__(message)
        self.message = message
        self.status = status
        self.extra = extra


def load_json(schema, partial=False):
    """Достаёт JSON из запроса и валидирует схемой marshmallow.
    Любая проблема -> ApiError 400 (роуту не нужно ничего проверять руками)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ApiError("Request body must be a JSON object", 400)
    try:
        data = schema.load(payload, partial=partial)
    except ValidationError as err:
        raise ApiError("Validation error", 400, details=err.messages)
    if partial and not data:
        raise ApiError("No fields to update", 400)
    return data


def clean_name(value):
    """Обрезает пробелы по краям и не даёт сохранить пустое имя."""
    value = (value or "").strip()
    if not value:
        raise ApiError("Name must not be empty", 400)
    return value


def int_arg(name, default, minimum, maximum):
    """Целое число из строки запроса (?page=2&limit=50) с границами.
    Нет параметра -> default; не число или вне границ -> ApiError 400."""
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ApiError(f"Invalid '{name}': must be an integer", 400)
    if not minimum <= value <= maximum:
        raise ApiError(f"Invalid '{name}': must be between {minimum} and {maximum}", 400)
    return value
