import secrets
from datetime import datetime, timedelta

from flask import Blueprint, request, jsonify
from sqlalchemy import or_

from app import db
from app.models import Project, ProjectMember, ProjectInvite
from app.auth import auth_required

projects_bp = Blueprint('projects', __name__)


@projects_bp.get('/')
@auth_required
def list_projects():
    rows = (
        db.session.query(Project)
        .outerjoin(ProjectMember, ProjectMember.project_id == Project.id)
        .filter(or_(Project.owner_id == request.user_id,
                    ProjectMember.user_id == request.user_id))
        .distinct()
        .all()
    )
    return jsonify([{
        'id': p.id,
        'name': p.name,
        'owner_id': p.owner_id,
        'created_at': p.created_at.isoformat() if p.created_at else None
    } for p in rows])


@projects_bp.post('/')
@auth_required
def create_project():
    d = request.get_json() or {}
    if not d.get('name'):
        return jsonify({'error': 'name required'}), 400

    p = Project(owner_id=request.user_id, name=d['name'])
    db.session.add(p)
    db.session.flush()  # получаем p.id до commit

    db.session.add(ProjectMember(project_id=p.id, user_id=request.user_id))
    db.session.commit()

    return jsonify({
        'id': p.id,
        'name': p.name,
        'owner_id': p.owner_id,
        'created_at': p.created_at.isoformat() if p.created_at else None
    })


@projects_bp.get('/<pid>')
@auth_required
def get_project(pid):
    p = Project.query.get(pid)
    if not p:
        return jsonify({'error': 'Not found'}), 404
    members = ProjectMember.query.filter_by(project_id=pid).all()
    return jsonify({
        'id': p.id,
        'name': p.name,
        'owner_id': p.owner_id,
        'created_at': p.created_at.isoformat() if p.created_at else None,
        'members': [{'id': m.id, 'user_id': m.user_id, 'role_id': m.role_id} for m in members]
    })


@projects_bp.post('/<pid>/members')
@auth_required
def add_member(pid):
    d = request.get_json() or {}
    if not d.get('user_id'):
        return jsonify({'error': 'user_id required'}), 400

    exists = ProjectMember.query.filter_by(
        project_id=pid, user_id=d['user_id']
    ).first()
    if exists:
        return jsonify({'error': 'Already a member'}), 409

    m = ProjectMember(
        project_id=pid,
        user_id=d['user_id'],
        role_id=d.get('role_id')
    )
    db.session.add(m)
    db.session.commit()
    return jsonify({'id': m.id, 'user_id': m.user_id, 'role_id': m.role_id})


@projects_bp.post('/<pid>/invites')
@auth_required
def create_invite(pid):
    token = secrets.token_hex(24)
    inv = ProjectInvite(
        project_id=pid,
        invited_by=request.user_id,
        token=token,
        expires_at=datetime.utcnow() + timedelta(days=7)
    )
    db.session.add(inv)
    db.session.commit()
    return jsonify({
        'token': token,
        'expires_at': inv.expires_at.isoformat()
    })


@projects_bp.post('/invites/<token>/accept')
@auth_required
def accept_invite(token):
    inv = ProjectInvite.query.filter_by(token=token, is_used=False).first()
    if not inv or inv.expires_at < datetime.utcnow():
        return jsonify({'error': 'Invalid or expired'}), 400

    exists = ProjectMember.query.filter_by(
        project_id=inv.project_id, user_id=request.user_id
    ).first()
    if not exists:
        db.session.add(ProjectMember(
            project_id=inv.project_id,
            user_id=request.user_id
        ))
    inv.is_used = True
    db.session.commit()
    return jsonify({'ok': True, 'project_id': inv.project_id})