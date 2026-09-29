import secrets
from datetime import datetime, timedelta

from flask import Blueprint, request, jsonify

from app import db
from app.models import Group, GroupMember, GroupInvite
from app.auth import auth_required

groups_bp = Blueprint('groups', __name__)


@groups_bp.get('/project/<pid>')
@auth_required
def list_groups(pid):
    gs = Group.query.filter_by(project_id=pid).all()
    return jsonify([{
        'id': g.id,
        'project_id': g.project_id,
        'created_by': g.created_by,
        'name': g.name,
        'created_at': g.created_at.isoformat() if g.created_at else None
    } for g in gs])


@groups_bp.post('/')
@auth_required
def create_group():
    d = request.get_json() or {}
    if not d.get('project_id') or not d.get('name'):
        return jsonify({'error': 'project_id and name required'}), 400

    g = Group(
        project_id=d['project_id'],
        created_by=request.user_id,
        name=d['name']
    )
    db.session.add(g)
    db.session.commit()
    return jsonify({
        'id': g.id,
        'project_id': g.project_id,
        'created_by': g.created_by,
        'name': g.name
    })


@groups_bp.get('/<gid>')
@auth_required
def get_group(gid):
    g = Group.query.get(gid)
    if not g:
        return jsonify({'error': 'Not found'}), 404
    members = GroupMember.query.filter_by(group_id=gid).all()
    return jsonify({
        'id': g.id,
        'project_id': g.project_id,
        'name': g.name,
        'members': [{'id': m.id, 'user_id': m.user_id, 'role': m.role} for m in members]
    })


@groups_bp.post('/<gid>/members')
@auth_required
def add_member(gid):
    d = request.get_json() or {}
    if not d.get('user_id'):
        return jsonify({'error': 'user_id required'}), 400

    exists = GroupMember.query.filter_by(group_id=gid, user_id=d['user_id']).first()
    if exists:
        return jsonify({'error': 'Already a member'}), 409

    m = GroupMember(
        group_id=gid,
        user_id=d['user_id'],
        role=d.get('role', 'member')
    )
    db.session.add(m)
    db.session.commit()
    return jsonify({'id': m.id, 'user_id': m.user_id, 'role': m.role})


@groups_bp.post('/<gid>/invites')
@auth_required
def create_invite(gid):
    token = secrets.token_hex(24)
    inv = GroupInvite(
        group_id=gid,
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


@groups_bp.post('/invites/<token>/accept')
@auth_required
def accept_invite(token):
    inv = GroupInvite.query.filter_by(token=token, is_used=False).first()
    if not inv or inv.expires_at < datetime.utcnow():
        return jsonify({'error': 'Invalid or expired'}), 400

    exists = GroupMember.query.filter_by(
        group_id=inv.group_id, user_id=request.user_id
    ).first()
    if not exists:
        db.session.add(GroupMember(
            group_id=inv.group_id,
            user_id=request.user_id
        ))
    inv.is_used = True
    db.session.commit()
    return jsonify({'ok': True, 'group_id': inv.group_id})