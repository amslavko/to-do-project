"""Общие помощники для моделей — чтобы не повторять одно и то же в каждом файле."""
import uuid
from datetime import datetime, timezone
from sqlalchemy.dialects.postgresql import UUID
from app import db


def uuid_pk():
    """Первичный ключ-UUID. Генерируется на стороне приложения (uuid.uuid4),
    а не базой — так ID задачи/проекта уже известен сразу после создания объекта
    в Python, ещё до commit() в базу."""
    return db.Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def utcnow():
    """Текущее время в UTC. Передаётся как функция (не вызов), чтобы SQLAlchemy
    вычислял его при каждой вставке строки, а не один раз при запуске сервера."""
    return datetime.now(timezone.utc)
