import { useCallback, useEffect, useState } from 'react';
import { Link2, ShieldCheck, Trash2, UserPlus, X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { groups as groupsApi, invites as invitesApi } from '../api/client';
import { getInitials } from '../api/localStore';
import { canGrant, has } from '../permissions';
import RoleEditor from './RoleEditor';

// Members and dynamic roles of one group.
export default function GroupManageModal({ groupId, projectMembers, available, currentUserId, inviteLink, onClose, onChanged }) {
  const { t, content } = useLanguage();
  const [group, setGroup] = useState(null);
  const [roles, setRoles] = useState([]);
  const [error, setError] = useState('');
  const [newUser, setNewUser] = useState('');
  const [newRole, setNewRole] = useState('');
  const [link, setLink] = useState('');

  const load = useCallback(async () => {
    const [info, roleList] = await Promise.all([groupsApi.get(groupId), groupsApi.roles(groupId)]);
    setGroup(info); setRoles(roleList);
  }, [groupId]);

  useEffect(() => { load().catch((err) => setError(err.message)); }, [load]);

  // Any change here can change my own permissions/visible tasks -> refresh the app too.
  const run = async (action) => {
    setError('');
    try {
      await action();
      await load();
      onChanged();
    } catch (err) { setError(err.message); }
  };

  const perms = group?.my_permissions || [];
  const canManageMembers = has(perms, 'member.manage');
  const memberIds = new Set((group?.members || []).map((member) => member.user_id));
  const candidates = projectMembers.filter((member) => !memberIds.has(member.id));
  // Only roles whose permissions I have myself can be given out (the server checks the same).
  const grantableRoles = roles.filter((role) => canGrant(perms, role.permissions));
  const defaultRoleId = grantableRoles.find((role) => role.name === 'Member')?.id || grantableRoles[0]?.id || '';
  const lockReason = (member) => {
    if (member.is_project_owner) return t('Rola właściciela projektu nie może być zmieniona.');
    if (member.user_id === currentUserId) return t('Nie możesz zmienić własnej roli.');
    if (!canGrant(perms, member.role_permissions)) return t('Ta osoba ma uprawnienia, których nie masz.');
    return '';
  };

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="modal task-modal group-manage-modal" role="dialog" aria-modal="true" onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head"><div><span className="eyebrow">{t('Grupa')}</span><h2 className="modal-title-wrap">{group ? content(group.name) : t('Ładowanie...')}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
        {error && <div className="auth-error" role="alert">{error}</div>}

        {group && <>
          <div className="detail-section">
            <span className="detail-label">{t('Uczestnicy grupy')} ({group.members.length})</span>
            {group.members.map((member) => { const reason = lockReason(member); const editable = canManageMembers && !reason;
              return <div className="table-row compact-row" key={member.id}>
              <div className="person"><div className="avatar small">{getInitials(member.username)}</div><div><strong>{member.username}{member.user_id === currentUserId ? ` (${t('Ty')})` : ''}</strong></div></div>
              <div className="role-select" title={canManageMembers ? reason || undefined : undefined}><ShieldCheck size={15} /><select value={member.role_id} disabled={!editable}
                onChange={(event) => run(() => groupsApi.changeMemberRole(groupId, member.user_id, event.target.value))}>
                {(editable ? grantableRoles : roles.filter((role) => role.id === member.role_id)).map((role) => <option key={role.id} value={role.id}>{content(role.name)}</option>)}</select></div>
              {(editable || member.user_id === currentUserId)
                ? <button type="button" className="icon-btn danger-ghost" title={t('Usuń z grupy')} aria-label={t('Usuń z grupy')}
                  onClick={() => { if (window.confirm(t('Usunąć tę osobę z grupy?'))) run(() => groupsApi.removeMember(groupId, member.user_id)); }}><Trash2 size={15} /></button>
                : <span />}
            </div>; })}
            {!group.members.length && <div className="empty-state compact">{t('W tej grupie nie ma jeszcze nikogo.')}</div>}
          </div>

          {canManageMembers && <div className="detail-section">
            <span className="detail-label">{t('Dodaj osobę z projektu')}</span>
            {candidates.length ? <div className="add-member-row">
              <select value={newUser} onChange={(event) => setNewUser(event.target.value)}>
                <option value="">{t('Wybierz osobę')}</option>
                {candidates.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}
              </select>
              <select value={newRole || defaultRoleId} onChange={(event) => setNewRole(event.target.value)}>
                {grantableRoles.map((role) => <option key={role.id} value={role.id}>{content(role.name)}</option>)}
              </select>
              <button type="button" className="btn primary" disabled={!newUser}
                onClick={() => run(async () => { await groupsApi.addMember(groupId, newUser, newRole || defaultRoleId); setNewUser(''); })}>
                <UserPlus size={15} /> {t('Dodaj')}</button>
            </div> : <span className="muted">{t('Wszyscy uczestnicy projektu są już w tej grupie.')}</span>}
          </div>}

          {has(perms, 'invite.create') && <div className="detail-section">
            <span className="detail-label">{t('Zaproszenie linkiem')}</span>
            <div className="add-member-row">
              <button type="button" className="btn secondary" onClick={() => run(async () => {
                const invite = await invitesApi.createGroup(groupId, newRole || defaultRoleId);
                setLink(inviteLink('group', invite.token));
              })}><Link2 size={15} /> {t('Utwórz link')}</button>
              {link && <input readOnly value={link} onFocus={(event) => event.target.select()} />}
            </div>
          </div>}

          <div className="detail-section">
            <span className="detail-label">{t('Role w grupie')}</span>
            <RoleEditor roles={roles} available={available} canManage={has(perms, 'role.manage')} myPermissions={perms}
              onCreate={(data) => groupsApi.createRole(groupId, data).then(() => load())}
              onUpdate={(roleId, data) => groupsApi.updateRole(groupId, roleId, data).then(() => { load(); onChanged(); })}
              onDelete={(roleId) => groupsApi.removeRole(groupId, roleId).then(() => load())} />
          </div>
        </>}
      </section>
    </div>
  );
}
