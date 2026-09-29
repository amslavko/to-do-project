from datetime import datetime

from flask import Blueprint, request, jsonify

from app import db
from app.models import Task, TaskAssignee, Comment
from app.auth import auth_required

tasks_bp = Blueprint('tasks', __name__)


def serialize(t):
    return {
        'id': t.id,
        'project_id': t.project_id,
        'group_id': t.group_id,
        'created_by': t.created_by,
        'title': t.title,
        'description': t.description,
        'status': t.status,
        'priority': t.priority,
        'due_at': t.due_at.isoformat() if t.due_at else None,
        'created_at': t.created_at.isoformat() if t.created_at else None,
        'completed_at': t.completed_at.isoformat() if t.completed_at else None,
    }


@tasks_bp.get('/project/<pid>')
@auth_required
def list_tasks(pid):
    q = Task.query.filter_by(project_id=pid)
    gid = request.args.get('group_id')
    if gid:
        q = q.filter_by(group_id=gid)
    rows = q.order_by(Task.created_at.desc()).all()
    return jsonify([serialize(t) for t in rows])


@tasks_bp.get('/<tid>')
@auth_required
def get_task(tid):
    t = Task.query.get(tid)
    if not t:
        return jsonify({'error': 'Not found'}), 404

    assignees = TaskAssignee.query.filter_by(task_id=tid).all()
    comments = Comment.query.filter_by(task_id=tid).order_by(Comment.created_at).all()

    data = serialize(t)
    data['assignees'] = [
        {'id': a.id, 'user_id': a.user_id,
         'assigned_at': a.assigned_at.isoformat() if a.assigned_at else None}
        for a in assignees
    ]
    data['comments'] = [
        {'id': c.id, 'user_id': c.user_id, 'content': c.content,
         'created_at': c.created_at.isoformat() if c.created_at else None}
        for c in comments
    ]
    return jsonify(data)


@tasks_bp.post('/')
@auth_required
def create_task():
    d = request.get_json() or {}
    if not d.get('project_id') or not d.get('title'):
        return jsonify({'error': 'project_id and title required'}), 400

    due_at = None
    if d.get('due_at'):
        try:
            due_at = datetime.fromisoformat(d['due_at'])
        except ValueError:
            return jsonify({'error': 'Invalid due_at format'}), 400

    t = Task(
        project_id=d['project_id'],
        group_id=d.get('group_id'),
        created_by=request.user_id,
        title=d['title'],
        description=d.get('description'),
        status=d.get('status', 'todo'),
        priority=d.get('priority', 'medium'),
        due_at=due_at
    )
    db.session.add(t)
    db.session.commit()
    return jsonify(serialize(t))


@tasks_bp.patch('/<tid>')
@auth_required
def update_task(tid):
    t = Task.query.get(tid)
    if not t:
        return jsonify({'error': 'Not found'}), 404

    d = request.get_json() or {}
    for f in ('title', 'description', 'status', 'priority', 'group_id'):
        if f in d:
            setattr(t, f, d[f])

    if 'due_at' in d:
        if d['due_at']:
            try:
                t.due_at = datetime.fromisoformat(d['due_at'])
            except ValueError:
                return jsonify({'error': 'Invalid due_at format'}), 400
        else:
            t.due_at = None

    if d.get('status') == 'done' and not t.completed_at:
        t.completed_at = datetime.utcnow()
    elif 'status' in d and d['status'] != 'done':
        t.completed_at = None

    db.session.commit()
    return jsonify(serialize(t))


@tasks_bp.delete('/<tid>')
@auth_required
def delete_task(tid):
    t = Task.query.get(tid)
    if t:
        db.session.delete(t)
        db.session.commit()
    return jsonify({'ok': True})


@tasks_bp.post('/<tid>/assignees')
@auth_required
def add_assignee(tid):
    d = request.get_json() or {}
    if not d.get('user_id'):
        return jsonify({'error': 'user_id required'}), 400

    exists = TaskAssignee.query.filter_by(task_id=tid, user_id=d['user_id']).first()
    if exists:
        return jsonify({'id': exists.id, 'user_id': exists.user_id})

    a = TaskAssignee(task_id=tid, user_id=d['user_id'])
    db.session.add(a)
    db.session.commit()
    return jsonify({'id': a.id, 'user_id': a.user_id})


@tasks_bp.delete('/<tid>/assignees/<uid>')
@auth_required
def remove_assignee(tid, uid):
    a = TaskAssignee.query.filter_by(task_id=tid, user_id=uid).first()
    if a:
        db.session.delete(a)
        db.session.commit()
    return jsonify({'ok': True})