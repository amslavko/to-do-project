from flask import Blueprint, request, jsonify

from app import db
from app.models import Comment, User
from app.auth import auth_required

comments_bp = Blueprint('comments', __name__)


@comments_bp.get('/task/<tid>')
@auth_required
def list_comments(tid):
    rows = (
        db.session.query(Comment, User.username)
        .join(User, User.id == Comment.user_id)
        .filter(Comment.task_id == tid)
        .order_by(Comment.created_at)
        .all()
    )
    return jsonify([{
        'id': c.id,
        'task_id': c.task_id,
        'user_id': c.user_id,
        'username': username,
        'content': c.content,
        'created_at': c.created_at.isoformat() if c.created_at else None
    } for c, username in rows])


@comments_bp.post('/task/<tid>')
@auth_required
def add_comment(tid):
    d = request.get_json() or {}
    if not d.get('content'):
        return jsonify({'error': 'content required'}), 400

    c = Comment(
        task_id=tid,
        user_id=request.user_id,
        content=d['content']
    )
    db.session.add(c)
    db.session.commit()
    return jsonify({
        'id': c.id,
        'task_id': c.task_id,
        'user_id': c.user_id,
        'content': c.content,
        'created_at': c.created_at.isoformat() if c.created_at else None
    })


@comments_bp.delete('/<cid>')
@auth_required
def delete_comment(cid):
    c = Comment.query.filter_by(id=cid, user_id=request.user_id).first()
    if c:
        db.session.delete(c)
        db.session.commit()
    return jsonify({'ok': True})