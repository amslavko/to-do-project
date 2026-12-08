"""Регистрация и логин. Эндпоинты строго по OpenAPI-контракту:
  POST /api/auth/register -> {user: {id, username, email}, token}
  POST /api/auth/login    -> {user: {id, username, email}, token}
  GET  /api/auth/me       -> {id, username, email, created_at, projects_count}  (нужен токен)
Ошибки всегда в формате {"error": "..."}.
"""
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required
from marshmallow import Schema, fields, validate, ValidationError, EXCLUDE
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

from app import db
from app.models import User, ProjectMember

auth_bp = Blueprint('auth', __name__)


USERNAME_MAX = 30          # длиннее не помещается в меню и списках участников


class RegisterSchema(Schema):
    class Meta:
        unknown = EXCLUDE  # лишние поля в JSON просто игнорируем

    username = fields.Str(required=True, validate=validate.Length(min=3, max=USERNAME_MAX))
    email = fields.Email(required=True, validate=validate.Length(max=255))
    password = fields.Str(required=True, validate=validate.Length(min=6, max=128))


class LoginSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    email = fields.Email(required=True)
    password = fields.Str(required=True)


def _error(message, status, **extra):
    return jsonify({"error": message, **extra}), status


def _auth_response(user):
    token = create_access_token(identity=str(user.id))
    return jsonify({
        "user": {"id": str(user.id), "username": user.username, "email": user.email},
        "token": token,
    })


def _load_json(schema):
    """Достаёт JSON из запроса и прогоняет через схему. Возвращает (данные, ошибка)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, _error("Request body must be a JSON object", 400)
    try:
        return schema.load(payload), None
    except ValidationError as err:
        return None, _error("Validation error", 400, details=err.messages)


@auth_bp.route('/register', methods=['POST'])
def register():
    data, error = _load_json(RegisterSchema())
    if error:
        return error

    username = data['username'].strip()
    email = data['email'].strip().lower()

    if User.query.filter_by(email=email).first():
        return _error("Email already registered", 409)
    if User.query.filter_by(username=username).first():
        return _error("Username already taken", 409)

    user = User(
        username=username,
        email=email,
        password_hash=generate_password_hash(data['password']),
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        # два одинаковых запроса прилетели одновременно — проверки выше обе
        # прошли, но unique-ограничение в БД отсекло второй
        db.session.rollback()
        return _error("Email or username already exists", 409)

    return _auth_response(user)


@auth_bp.route('/login', methods=['POST'])
def login():
    data, error = _load_json(LoginSchema())
    if error:
        return error

    email = data['email'].strip().lower()
    user = User.query.filter_by(email=email).first()

    # одно и то же сообщение для "нет такого email" и "неверный пароль" —
    # чтобы по ответу нельзя было выяснить, какие email зарегистрированы
    if user is None or not check_password_hash(user.password_hash, data['password']):
        return _error("Invalid email or password", 401)

    return _auth_response(user)


@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    """Данные своего аккаунта — для меню пользователя на фронтенде."""
    from app.permissions import current_user   # здесь, чтобы не было циклического импорта
    user = current_user()
    return jsonify({
        "id": str(user.id),
        "username": user.username,
        "email": user.email,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "projects_count": ProjectMember.query.filter_by(user_id=user.id).count(),
    })
