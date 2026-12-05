import { X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { getInitials } from '../api/localStore';
import { PERMISSION_LABELS } from '../permissions';

// Test version of the account page: who I am and what I can do in the current project.
export default function AccountModal({ account, user, projectName, projectRole, projectPermissions = [], groups = [], onClose, onLogout }) {
  const { t, content } = useLanguage();
  const data = account || user || {};
  const myGroups = groups.filter((group) => group.my_role);

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="modal task-modal" role="dialog" aria-modal="true" onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head"><div><span className="eyebrow">{t('Moje konto')}</span><h2>{data.username}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>

        <div className="account-head big"><div className="avatar">{getInitials(data.username)}</div>
          <div><strong>{data.username}</strong><span>{data.email}</span></div></div>
        <dl className="account-info">
          <dt>{t('Nazwa użytkownika')}</dt><dd>{data.username}</dd>
          <dt>{t('Adres e-mail')}</dt><dd>{data.email}</dd>
          <dt>{t('Konto od')}</dt><dd>{data.created_at ? new Date(data.created_at).toLocaleString() : '—'}</dd>
          <dt>{t('Projekty')}</dt><dd>{data.projects_count ?? '—'}</dd>
          <dt>ID</dt><dd className="mono">{data.id}</dd>
        </dl>

        {projectName && <div className="detail-section">
          <span className="detail-label">{t('W projekcie')} «{projectName}»: {projectRole ? content(projectRole) : '—'}</span>
          <div className="perm-chips">
            {projectPermissions.length
              ? projectPermissions.map((permission) => <span className="perm-chip" key={permission}>{t(PERMISSION_LABELS[permission] || permission)}</span>)
              : <span className="muted">{t('Tylko podgląd')}</span>}
          </div>
        </div>}

        {projectName && <div className="detail-section">
          <span className="detail-label">{t('Moje grupy')}</span>
          {myGroups.map((group) => <div className="role-row" key={group.id}>
            <div className="role-row-head"><strong>{content(group.name)}</strong><span className="muted">{content(group.my_role)}</span></div>
          </div>)}
          {!myGroups.length && <span className="muted">{t('Nie należysz do żadnej grupy.')}</span>}
        </div>}

        <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Zamknij')}</button>
          <button type="button" className="btn primary" onClick={onLogout}>{t('Wyloguj')}</button></div>
      </section>
    </div>
  );
}
