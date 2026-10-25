import { useState } from 'react';
import { UserPlus, Trash2, ShieldCheck } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

const roles = ['Owner', 'Admin', 'Editor', 'Member', 'Viewer'];
const roleNames = { Owner: 'Właściciel', Admin: 'Administrator', Editor: 'Redaktor', Member: 'Członek', Viewer: 'Obserwator' };

export default function MembersPage({ members, onInvite, onRoleChange, onRemove }) {
  const { t, content } = useLanguage();
  const [formOpen, setFormOpen] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('Member');
  const [error, setError] = useState('');

  function submit(event) {
    event.preventDefault();
    if (members.some((member) => member.email.toLowerCase() === email.trim().toLowerCase())) {
      setError(t('Ten adres e-mail jest już dodany do projektu.'));
      return;
    }
    onInvite(name, email, role);
    setName(''); setEmail(''); setRole('Member'); setError(''); setFormOpen(false);
  }

  return (
    <>
      <div className="page-head"><div><span className="eyebrow">{t('Zespół projektu')}</span><h1>{t('Uczestnicy i role')}</h1><p>{t('Dodawaj osoby i przypisuj im role w projekcie.')}</p></div>
        <button className="btn primary" onClick={() => setFormOpen((value) => !value)}><UserPlus size={17} /> {t('Dodaj uczestnika')}</button></div>
      {formOpen && <form className="panel inline-create invite-form" onSubmit={submit}>
        <label>{t('Imię i nazwisko')}<input required value={name} onChange={(event) => setName(event.target.value)} placeholder={t('Imię uczestnika')} /></label>
        <label>{t('Adres e-mail')}<input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="name@example.com" /></label>
        <label>{t('Rola')}<select value={role} onChange={(event) => setRole(event.target.value)}>{roles.filter((item) => item !== 'Owner').map((item) => <option key={item} value={item}>{t(roleNames[item])}</option>)}</select></label>
        {error && <div className="auth-error">{error}</div>}
        <div className="inline-actions"><button type="button" className="btn secondary" onClick={() => setFormOpen(false)}>{t('Anuluj')}</button><button className="btn primary">{t('Dodaj')}</button></div>
      </form>}
      <div className="panel table-panel">
        <div className="table-head"><strong>{t('Dostęp do projektu')}</strong><span>{members.length} {t('uczestników')}</span></div>
        {members.map((member) => <div className="table-row" key={member.id}>
          <div className="person"><div className="avatar">{member.initials}</div><div><strong>{member.name}</strong><span>{member.email}</span></div></div>
          <div className="role-select"><ShieldCheck size={15} /><select aria-label={`${t('Rola')} — ${member.name}`} value={member.role} disabled={member.role === 'Owner'} onChange={(event) => onRoleChange(member.id, event.target.value)}>{roles.map((item) => <option key={item} value={item}>{t(roleNames[item])}</option>)}</select></div>
          {member.role === 'Owner' ? <span className="owner-badge">{t('Właściciel')}</span> : <button className="icon-btn danger-ghost" onClick={() => { if (window.confirm(t('Czy na pewno usunąć tę osobę z projektu?'))) onRemove(member.id); }} aria-label={t('Usuń uczestnika')} title={t('Usuń uczestnika')}><Trash2 size={15} /></button>}
        </div>)}
        {!members.length && <div className="empty-state compact">{t('Nie ma jeszcze uczestników.')}</div>}
      </div>
      <p className="page-footnote">{t('Role w trybie demo są informacyjne. Prawdziwa kontrola uprawnień musi działać po stronie serwera.')}</p>
    </>
  );
}

