"""Приглашения по ссылке — в проект и в группу.

Как это работает:
  1. Человек с правом invite.create создаёт приглашение и получает token. Токен показывается
     ОДИН раз (в списке приглашений его нет — иначе можно было бы "украсть" чужое приглашение).
  2. Он отправляет другому ссылку вида  https://<сайт>/invite/<token>  (страницу делает фронтенд).
  3. Получатель входит в аккаунт, фронтенд показывает GET .../invites/<token> («вас зовут в X
     с ролью Y»), потом POST .../invites/<token>/accept — и человек в проекте/группе.

Правила безопасности:
  * приглашение одноразовое и живёт 7 дней; принять его могут только один раз даже при
    одновременных нажатиях (проверка "использовано?" и пометка — одной атомарной командой БД);
  * нельзя пригласить с ролью, права которой выше твоих; роль Creator выдать нельзя;
  * если пригласивший вышел из проекта или потерял право приглашать — его ссылки больше не работают;
  * если человек уже в проекте/группе, ссылка НЕ сгорает (её можно отдать другому).

Приглашение в ГРУППУ человека, которого ещё нет в проекте, добавляет его и в проект —
с ролью проекта «Member» (она по умолчанию только для просмотра), иначе он не увидит группу.
"""
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from marshmallow import Schema, fields, EXCLUDE
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.api_utils import ApiError, load_json
from app.models import (
    User, ProjectRole, ProjectMember, ProjectInvite,
    GroupRole, GroupMember, GroupInvite,
)
from app.permissions import (
    CREATOR_ROLE_NAME, current_user,
    require_project_permission, require_group_permission,
    effective_group_permissions, role_permissions, ensure_can_grant,
)

invites_bp = Blueprint('invites', __name__)

INVITE_LIFETIME = timedelta(days=7)
DEFAULT_ROLE_NAME = "Member"   # роль, которая выдаётся, если role_id не указан


class InviteSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    role_id = fields.UUID(load_default=None)


# ============================== общие помощники ==============================

def _now():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.isoformat() if dt else None


def _new_token():
    """Случайная строка, которую нельзя угадать перебором (256 бит)."""
    return secrets.token_urlsafe(32)


def _read_role_id():
    """Тело запроса необязательно: без него приглашение выдаётся с ролью по умолчанию."""
    if request.get_json(silent=True) is None:
        return None
    return load_json(InviteSchema()).get('role_id')


def _find_role_by_name(role_model, owner_column, owner_id, name):
    return role_model.query.filter(
        owner_column == owner_id,
        func.lower(role_model.name) == name.lower(),
    ).first()


def _pick_role(role_model, owner_column, owner_id, role_id, actor_permissions):
    """Какую роль получит приглашённый. Проверяет, что у тебя хватает прав её выдать."""
    if role_id is None:
        role = _find_role_by_name(role_model, owner_column, owner_id, DEFAULT_ROLE_NAME)
        if role is None:
            raise ApiError(
                f"There is no '{DEFAULT_ROLE_NAME}' role here — pass role_id explicitly", 400)
    else:
        role = role_model.query.filter(
            role_model.id == role_id, owner_column == owner_id).first()
        if role is None:
            raise ApiError("Role not found", 404)
    if role.name == CREATOR_ROLE_NAME:
        raise ApiError("The Creator role can't be assigned", 403)
    ensure_can_grant(actor_permissions, role_permissions(role))
    return role


def _invite_dict(invite, include_token=False):
    data = {
        "id": str(invite.id),
        "role_id": str(invite.role_id) if invite.role_id else None,
        "role_name": invite.role.name if invite.role else None,
        "invited_by": str(invite.invited_by),
        "invited_by_username": invite.inviter.username,
        "expires_at": _iso(invite.expires_at),
        "created_at": _iso(invite.created_at),
    }
    if include_token:
        data["token"] = invite.token
    return data


def _active(model):
    """Условие "приглашение ещё можно принять"."""
    return (model.is_used.is_(False)) & (model.expires_at > _now())


def _load_usable_invite(model, token):
    invite = model.query.filter_by(token=token).first()
    if invite is None:
        raise ApiError("Invite not found", 404)
    if invite.is_used:
        raise ApiError("Invite already used", 400)
    if invite.expires_at <= _now():
        raise ApiError("Invite expired", 400)
    return invite


def _claim(model, invite):
    """Помечает приглашение использованным ОДНОЙ командой БД.
    Если два человека нажали одновременно — команда сработает только у одного из них."""
    claimed = (
        model.query
        .filter(model.id == invite.id, _active(model))
        .update({"is_used": True}, synchronize_session=False)
    )
    if claimed != 1:
        raise ApiError("Invite already used", 400)


def _resolve_role(invite, role_model, owner_column, owner_id):
    """Если роль приглашения потом удалили — выдаём «Member», а если и её нет — ошибка."""
    if invite.role is not None:
        return invite.role
    role = _find_role_by_name(role_model, owner_column, owner_id, DEFAULT_ROLE_NAME)
    if role is None:
        raise ApiError(
            "The invite's role was deleted and there is no 'Member' role — ask for a new invite", 409)
    return role


def _invalid_invite():
    return ApiError("Invite is no longer valid — ask for a new one", 400)


# ============================== приглашения в ПРОЕКТ ==============================

def _prepare_project_invite(token):
    """Находит приглашение и проверяет, что оно всё ещё действует. -> (invite, role)"""
    invite = _load_usable_invite(ProjectInvite, token)
    role = _resolve_role(invite, ProjectRole, ProjectRole.project_id, invite.project_id)

    inviter = ProjectMember.query.filter_by(
        project_id=invite.project_id, user_id=invite.invited_by).first()
    inviter_perms = role_permissions(inviter.role) if inviter else set()
    if "invite.create" not in inviter_perms or not role_permissions(role) <= inviter_perms:
        raise _invalid_invite()
    return invite, role


@invites_bp.route('/projects/<uuid:project_id>/invites', methods=['POST'])
@jwt_required()
def create_project_invite(project_id):
    """Создать приглашение в проект. Тело (необязательно): {"role_id": "..."}."""
    user, project, me = require_project_permission(project_id, "invite.create")
    role = _pick_role(ProjectRole, ProjectRole.project_id, project.id,
                      _read_role_id(), role_permissions(me.role))

    invite = ProjectInvite(
        project=project, role=role, invited_by=user.id,
        token=_new_token(), expires_at=_now() + INVITE_LIFETIME)
    db.session.add(invite)
    db.session.commit()
    return jsonify(_invite_dict(invite, include_token=True)), 201


@invites_bp.route('/projects/<uuid:project_id>/invites', methods=['GET'])
@jwt_required()
def list_project_invites(project_id):
    """Действующие (не использованные и не просроченные) приглашения. Без токенов."""
    _, project, _ = require_project_permission(project_id, "invite.create")
    invites = (ProjectInvite.query
               .filter(ProjectInvite.project_id == project.id, _active(ProjectInvite))
               .order_by(ProjectInvite.created_at.desc()).all())
    return jsonify([_invite_dict(i) for i in invites])


@invites_bp.route('/projects/<uuid:project_id>/invites/<uuid:invite_id>', methods=['DELETE'])
@jwt_required()
def revoke_project_invite(project_id, invite_id):
    """Отозвать приглашение (ссылка перестанет работать)."""
    _, project, _ = require_project_permission(project_id, "invite.create")
    invite = ProjectInvite.query.filter_by(id=invite_id, project_id=project.id).first()
    if invite is None:
        raise ApiError("Invite not found", 404)
    db.session.delete(invite)
    db.session.commit()
    return jsonify({"deleted": True})


@invites_bp.route('/projects/invites/<token>', methods=['GET'])
@jwt_required()
def preview_project_invite(token):
    """Что это за приглашение — чтобы показать «Вас приглашают в X как Y» до принятия."""
    user = current_user()
    invite, role = _prepare_project_invite(token)
    already = ProjectMember.query.filter_by(
        project_id=invite.project_id, user_id=user.id).first() is not None
    return jsonify({
        "type": "project",
        "project_id": str(invite.project_id),
        "project_name": invite.project.name,
        "role_name": role.name,
        "invited_by_username": invite.inviter.username,
        "expires_at": _iso(invite.expires_at),
        "already_member": already,
    })


@invites_bp.route('/projects/invites/<token>/accept', methods=['POST'])
@jwt_required()
def accept_project_invite(token):
    user = current_user()
    invite, role = _prepare_project_invite(token)
    project = invite.project

    if ProjectMember.query.filter_by(project_id=project.id, user_id=user.id).first():
        raise ApiError("You are already a member of this project", 409)

    _claim(ProjectInvite, invite)
    db.session.add(ProjectMember(project=project, user=user, role=role))
    try:
        db.session.commit()
    except IntegrityError:          # тот же человек нажал дважды одновременно
        db.session.rollback()
        raise ApiError("You are already a member of this project", 409)

    return jsonify({
        "project_id": str(project.id),
        "project_name": project.name,
        "role_id": str(role.id),
        "role_name": role.name,
    })


# ============================== приглашения в ГРУППУ ==============================

def _prepare_group_invite(token):
    """-> (invite, group, role)"""
    invite = _load_usable_invite(GroupInvite, token)
    group = invite.group
    role = _resolve_role(invite, GroupRole, GroupRole.group_id, group.id)

    inviter = db.session.get(User, invite.invited_by)
    inviter_pm = ProjectMember.query.filter_by(
        project_id=group.project_id, user_id=invite.invited_by).first()
    inviter_perms = (effective_group_permissions(group, inviter, inviter_pm)
                     if inviter_pm else set())
    if "invite.create" not in inviter_perms or not role_permissions(role) <= inviter_perms:
        raise _invalid_invite()
    return invite, group, role


@invites_bp.route('/groups/<uuid:group_id>/invites', methods=['POST'])
@jwt_required()
def create_group_invite(group_id):
    """Создать приглашение в группу. Тело (необязательно): {"role_id": "..."} — роль ГРУППЫ."""
    user, group, perms = require_group_permission(group_id, "invite.create")
    role = _pick_role(GroupRole, GroupRole.group_id, group.id, _read_role_id(), perms)

    invite = GroupInvite(
        group=group, role=role, invited_by=user.id,
        token=_new_token(), expires_at=_now() + INVITE_LIFETIME)
    db.session.add(invite)
    db.session.commit()
    return jsonify(_invite_dict(invite, include_token=True)), 201


@invites_bp.route('/groups/<uuid:group_id>/invites', methods=['GET'])
@jwt_required()
def list_group_invites(group_id):
    _, group, _ = require_group_permission(group_id, "invite.create")
    invites = (GroupInvite.query
               .filter(GroupInvite.group_id == group.id, _active(GroupInvite))
               .order_by(GroupInvite.created_at.desc()).all())
    return jsonify([_invite_dict(i) for i in invites])


@invites_bp.route('/groups/<uuid:group_id>/invites/<uuid:invite_id>', methods=['DELETE'])
@jwt_required()
def revoke_group_invite(group_id, invite_id):
    _, group, _ = require_group_permission(group_id, "invite.create")
    invite = GroupInvite.query.filter_by(id=invite_id, group_id=group.id).first()
    if invite is None:
        raise ApiError("Invite not found", 404)
    db.session.delete(invite)
    db.session.commit()
    return jsonify({"deleted": True})


@invites_bp.route('/groups/invites/<token>', methods=['GET'])
@jwt_required()
def preview_group_invite(token):
    user = current_user()
    invite, group, role = _prepare_group_invite(token)
    in_project = ProjectMember.query.filter_by(
        project_id=group.project_id, user_id=user.id).first() is not None
    in_group = GroupMember.query.filter_by(
        group_id=group.id, user_id=user.id).first() is not None
    return jsonify({
        "type": "group",
        "project_id": str(group.project_id),
        "project_name": group.project.name,
        "group_id": str(group.id),
        "group_name": group.name,
        "role_name": role.name,
        "invited_by_username": invite.inviter.username,
        "expires_at": _iso(invite.expires_at),
        "already_member": in_group,
        "will_join_project": not in_project,
    })


@invites_bp.route('/groups/invites/<token>/accept', methods=['POST'])
@jwt_required()
def accept_group_invite(token):
    user = current_user()
    invite, group, role = _prepare_group_invite(token)

    if GroupMember.query.filter_by(group_id=group.id, user_id=user.id).first():
        raise ApiError("You are already a member of this group", 409)

    # Человека может не быть в проекте — тогда добавляем его и в проект (роль «Member»)
    project_role = None
    in_project = ProjectMember.query.filter_by(
        project_id=group.project_id, user_id=user.id).first() is not None
    if not in_project:
        project_role = _find_role_by_name(
            ProjectRole, ProjectRole.project_id, group.project_id, DEFAULT_ROLE_NAME)
        if project_role is None:
            raise ApiError(
                "The project has no 'Member' role — ask a project admin to add one", 409)

    _claim(GroupInvite, invite)
    if project_role is not None:
        db.session.add(ProjectMember(
            project_id=group.project_id, user=user, role=project_role))
    db.session.add(GroupMember(group=group, user=user, role=role))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("You are already a member of this group", 409)

    return jsonify({
        "project_id": str(group.project_id),
        "group_id": str(group.id),
        "group_name": group.name,
        "role_id": str(role.id),
        "role_name": role.name,
        "joined_project": project_role is not None,
    })
