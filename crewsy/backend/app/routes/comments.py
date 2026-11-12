"""Комментарии к задачам.   >>> ЗАДАЧА ТИПА 2 <<<

Что делать: найди в файле все места со знаком  ___  (три подчёркивания) и замени их на правильный код.
Подсказки лежат в комментариях рядом. Образец — app/routes/tasks.py (смотри create_task, get_task,
delete_task: они устроены точно так же). Полная инструкция: docs/step8-comments-instruction.md.

Пока в файле остались ___, роуты комментариев будут отвечать ошибкой 500 — это нормально.
Не меняй ничего, кроме мест со ___ (схема и сериализатор уже готовы).

Каждый роут устроен одинаково:
  1. @jwt_required()                  — без токена не пустит
  2. require_*()                      — проверка доступа/прав (бросает ApiError 404/403)
  3. load_json(Schema)                — валидация тела запроса (бросает ApiError 400)
  4. работа с БД через модели + commit
  5. return jsonify(...)
Ошибки нигде не возвращаем руками — просто raise ApiError("текст", код).
"""
from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required
from marshmallow import Schema, fields, validate, EXCLUDE

from app import db
from app.api_utils import ApiError, load_json, int_arg
from app.models import Comment
from app.permissions import require_task_access, require_task_permission

comments_bp = Blueprint('comments', __name__)


# ---------- схема запроса (ГОТОВО, не трогай) ----------
class CommentSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    content = fields.Str(required=True, validate=validate.Length(min=1, max=5000))


# ---------- сериализатор (ГОТОВО, не трогай): превращает комментарий из БД в словарь для JSON ----------
def _iso(dt):
    return dt.isoformat() if dt else None


def _comment_dict(comment):
    return {
        "id": str(comment.id),
        "task_id": str(comment.task_id),
        "user": {"id": str(comment.user_id), "username": comment.author.username},
        "content": comment.content,
        "created_at": _iso(comment.created_at),
    }


# ============================== 1. Список комментариев задачи ==============================

@comments_bp.route('/tasks/<uuid:task_id>/comments', methods=['GET'])
@jwt_required()
def list_comments(task_id):
    """Комментарии задачи от старых к новым. Смотреть может ЛЮБОЙ участник проекта.
    Ответ: {"items": [...], "page": 1, "limit": 20, "total": 3}"""
    # Образец: get_task в tasks.py. Нужна проверка «любой участник проекта, видящий задачу».
    _, task, _ = require_task_access(task_id)       # ___ = какая require_task_... функция? (см. шпаргалку в инструкции)

    page = int_arg("page", 1, 1, 1_000_000)         # готово: номер страницы
    limit = int_arg("limit", 20, 1, 100)            # готово: сколько комментариев на странице

    query = Comment.query.filter_by(task_id=task.id)
    total = query.count()
    comments = (
        query.order_by(Comment.created_at.asc(), Comment.id)
        .offset((page - 1) * limit)                 # ___ = сколько пропустить: (номер страницы - 1) * limit
        .limit(limit)
        .all()
    )
    return jsonify({
        "items": [_comment_dict(c) for c in comments],
        "page": page,                               # ___ = какая переменная?
        "limit": limit,
        "total": total,                             # ___ = какая переменная?
    })


# ============================== 2. Написать комментарий ==============================

@comments_bp.route('/tasks/<uuid:task_id>/comments', methods=['POST'])
@jwt_required()
def create_comment(task_id):
    """Добавить комментарий. Нужно право "comment.write" на эту задачу."""
    # Образец: delete_task в tasks.py (там проверяется право "task.delete").
    # Здесь нужна функция, которая проверяет ПРАВО, и право называется "comment.write".
    user, task, _ = require_task_permission(task_id, "comment.write")  # ___ = функция и строка с названием права

    data = load_json(CommentSchema())              # ___ = какая схема описана выше в файле?

    content = data['content'].strip()               # убираем пробелы по краям
    if not content:                                 # ___ = условие «текст пустой»
        raise ApiError("Content must not be empty", 400)

    comment = Comment(task=task, user_id=user.id, content=content)    # ___ = id автора (у user есть .id) и текст
    db.session.add(comment)
    db.session.commit()                             # ___ = какой метод сохраняет изменения в БД?
    return jsonify(_comment_dict(comment)), 201     # ___ = код ответа при создании


# ============================== 3. Удалить комментарий ==============================

@comments_bp.route('/comments/<uuid:comment_id>', methods=['DELETE'])
@jwt_required()
def delete_comment(comment_id):
    """Удалить комментарий. Может только его АВТОР или ВЛАДЕЛЕЦ проекта."""
    comment = db.session.get(Comment, comment_id)
    if comment is None:
        raise ApiError("Comment not found", 404)    # ___ = код «не найдено»

    # Проверка, что человек вообще участник проекта (чужому отвечаем 404, как везде).
    user, task, _ = require_task_access(comment.task_id)  # ___ = у комментария есть поле task_id

    # Удалять может автор ИЛИ владелец проекта. Владелец проекта: task.project.owner_id
    # Значит, ЗАПРЕЩАЕМ, если человек не автор И не владелец.
    if comment.user_id != user.id and task.project.owner_id != user.id:     # ___ = id текущего человека (user.id)
        raise ApiError("Forbidden: only the author or the project owner can delete a comment", 403)  # ___ = код «запрещено»

    db.session.delete(comment)                      # ___ = что удаляем?
    db.session.commit()
    return jsonify({"deleted": True})                  # ___ = True (с большой буквы!)
