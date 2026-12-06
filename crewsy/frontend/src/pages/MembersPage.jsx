import { useState } from 'react';
import { UserPlus, Trash2, ShieldCheck, Copy } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import RoleEditor from '../components/RoleEditor';
import { canGrant } from '../permissions';

// Project roles come from the backend (Creator / Admin / Member + custom ones).
export default function MembersPage({ members, roles = [], currentUserId, myPermissions = [], onInvite, onRoleChange, onRemove,
  canInvite, canManageMembers, canManageRoles, availablePermissions = [], onCreateRole, onUpdateRole, onDeleteRole }) {
  const { t, content } = useLanguage();
  // Only roles whose permissions I have myself can be given out (the server checks the same).
  const assignableRoles = roles.filter((role) => role.name !== 'Creator' && canGrant(myPermissions, role.permissions));
  const roleById = Object.fromEntries(roles.map((role) => [role.id, role]));
  const lockReason = (member) => {
    if (member.isOwner) return t('Rola właściciela projektu nie może być zmieniona.');
    if (member.id === currentUserId) return t('Nie możesz zmienić własnej roli.');
    if (!canGrant(myPermissions, roleById[member.roleId]?.permissions)) return t('Ta osoba ma uprawnienia, których nie masz.');
    return '';
  };
  const defaultRoleId = assignableRoles.find((role) => role.name === 'Member')?.id || assignableRoles[0]?.id || '';
  const [formOpen, setFormOpen] = useState(false);
  const [roleId, setRoleId] = useState('');
  const [link, setLink] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError(''); setLink('');
    try {
      setLink(await onInvite(roleId || defaultRoleId));
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  function copyLink() {
    navigator.clipboard?.writeText(link).catch(() => {});
  }

  return (
    <>
      <div className="page-head"><div><span className="eyebrow">{t('Zespół projektu')}</span><h1>{t('Uczestnicy i role')}</h1><p>{t('Zapraszaj osoby linkiem i przypisuj im role w projekcie.')}</p></div>
        {canInvite && <button className="btn primary" onClick={() => { setFormOpen((value) => !value); setLink(''); setError(''); }}><UserPlus size={17} /> {t('Dodaj uczestnika')}</button>}</div>
      {formOpen && <form className="panel inline-create" onSubmit={submit}>
        <label>{t('Rola')}<select value={roleId || defaultRoleId} onChange={(event) => setRoleId(event.target.value)}>{assignableRoles.map((role) => <option key={role.id} value={role.id}>{content(role.name)}</option>)}</select></label>
        <span className="muted">{t('Link jest jednorazowy i ważny 7 dni.')}</span>
        <div className="inline-actions"><button type="button" className="btn secondary" onClick={() => setFormOpen(false)}>{t('Anuluj')}</button><button className="btn primary" disabled={busy}>{t('Utwórz link')}</button></div>
        {link && <div className="invite-link"><input readOnly value={link} onFocus={(event) => event.target.select()} /><button type="button" className="btn secondary" onClick={copyLink}><Copy size={15} /> {t('Kopiuj')}</button></div>}
        {error && <div className="auth-error invite-link">{error}</div>}
      </form>}
      <div className="panel table-panel">
        <div className="table-head"><strong>{t('Dostęp do projektu')}</strong><span>{members.length} {t('uczestników')}</span></div>
        {members.map((member) => { const reason = lockReason(member); const editable = canManageMembers && !reason;
          return <div className="table-row" key={member.id}>
          <div className="person"><div className="avatar">{member.initials}</div><div><strong>{member.name}{member.id === currentUserId ? ` (${t('Ty')})` : ''}</strong><span>{member.email}</span></div></div>
          <div className="role-select" title={canManageMembers ? reason || undefined : undefined}><ShieldCheck size={15} /><select aria-label={`${t('Rola')} — ${member.name}`} value={member.roleId} disabled={!editable} onChange={(event) => onRoleChange(member.id, event.target.value)}>
            {(editable ? assignableRoles : roles.filter((role) => role.id === member.roleId)).map((role) => <option key={role.id} value={role.id}>{content(role.name)}</option>)}
          </select></div>
          {member.isOwner ? <span className="owner-badge">{t('Właściciel')}</span> : !(editable || member.id === currentUserId) ? <span /> : <button className="icon-btn danger-ghost" onClick={() => { if (window.confirm(t(member.id === currentUserId ? 'Czy na pewno chcesz opuścić projekt?' : 'Czy na pewno usunąć tę osobę z projektu?'))) onRemove(member.id); }} aria-label={t('Usuń uczestnika')} title={t('Usuń uczestnika')}><Trash2 size={15} /></button>}
        </div>; })}
        {!members.length && <div className="empty-state compact">{t('Nie ma jeszcze uczestników.')}</div>}
      </div>
      <div className="panel table-panel">
        <div className="table-head"><strong>{t('Role w projekcie')}</strong><span>{t('Rola projektu działa we wszystkich grupach')}</span></div>
        <RoleEditor roles={roles} available={availablePermissions} canManage={canManageRoles} myPermissions={myPermissions} lockedNames={['Creator']}
          onCreate={onCreateRole} onUpdate={onUpdateRole} onDelete={onDeleteRole} />
      </div>
      <p className="page-footnote">{t('Uprawnienia ról sprawdza serwer — jeśli czegoś nie możesz zrobić, zobaczysz komunikat o błędzie.')}</p>
    </>
  );
}
