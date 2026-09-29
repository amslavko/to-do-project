from functools import wraps
from datetime import datetime, timedelta, timezone

import jwt
from flask import Blueprint, request, jsonify, current_app
from werkzeug.security import generate_password_hash, check_password_hash

from app import db
from app.models import User

auth_bp = Blueprint('auth', __name__)


def make_token(user_id):
    exp = datetime.now(timezone.utc) + timedelta(
        hours=int(current_app.config.get('JWT_EXPIRES_HOURS', 168))
    )
    return jwt.encode(
        {'id': user_id, 'exp': exp},
        current_app.config['SECRET_KEY'],
        algorithm='HS256'
    )


def auth_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        header = request.headers.get('Authorization', '')
        if not header.startswith('Bearer '):
            return jsonify({'error': 'No token'}), 401
        token = header[7:]
        try:
            data = jwt.decode(
                token,
                current_app.config['SECRET_KEY'],
                algorithms=['HS256']
            )
            request.user_id = data['id']
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        return f(*args, **kwargs)
    return wrapper


@auth_bp.post('/register')
def register():
    d = request.get_json() or {}
    if not all(k in d for k in ('username', 'email', 'password')):
        return jsonify({'error': 'Missing fields'}), 400

    exists = User.query.filter(
        (User.email == d['email']) | (User.username == d['username'])
    ).first()
    if exists:
        return jsonify({'error': 'Already exists'}), 409

    u = User(
        username=d['username'],
        email=d['email'],
        password_hash=generate_password_hash(d['password'])
    )
    db.session.add(u)
    db.session.commit()

    return jsonify({
        'user': {'id': u.id, 'username': u.username, 'email': u.email},
        'token': make_token(u.id)
    })


@auth_bp.post('/login')
def login():
    d = request.get_json() or {}
    u = User.query.filter_by(email=d.get('email')).first()
    if not u or not check_password_hash(u.password_hash, d.get('password', '')):
        return jsonify({'error': 'Invalid credentials'}), 401

    return jsonify({
        'user': {'id': u.id, 'username': u.username, 'email': u.email},
        'token': make_token(u.id)
    })