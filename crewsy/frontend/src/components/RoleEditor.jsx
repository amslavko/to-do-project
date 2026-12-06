import { useState } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { PERMISSION_LABELS, canGrant, has } from '../permissions';

function PermissionPicker({ available, value, onChange, myPermissions }) {
  const { t } = useLanguage();
  const toggle = (permission) => onChange(value.includes(permission)
    ? value.filter((item) => item !== permission)
    : [...value, permission]);
  return (
    <div className="perm-grid">
      {available.map((permission) => {
        const allowed = !myPermissions || has(myPermissions, permission);
        return <label key={permission} className={allowed ? 'perm-check' : 'perm-check disabled'}
          title={allowed ? undefined : t('Możesz nadać tylko uprawnienia, które masz sam.')}>
        <input type="checkbox" checked={value.includes(permission)} disabled={!allowed} onChange={() => toggle(permission)} />
        <span>{t(PERMISSION_LABELS[permission] || permission)}</span>
      </label>;
      })}
    </div>
  );
}

function RoleForm({ available, initial, onSubmit, onCancel, submitLabel, myPermissions }) {
  const { t } = useLanguage();
  const [name, setName] = useState(initial?.name || '');
  const [permissions, setPermissions] = useState(initial?.permissions || []);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (!name.trim()) { setError(t('Pole nie może zawierać samych spacji.')); return; }
    setBusy(true); setError('');
    try {
      await onSubmit({ name: name.trim(), permissions });
    } catch (err) { setError(err.message); setBusy(false); }
  }

  return (
    <form className="role-form" onSubmit={submit}>
      <label>{t('Nazwa roli')}<input required maxLength={50} value={name} onChange={(event) => setName(event.target.value)} placeholder={t('Na przykład: Programista')} /></label>
      <PermissionPicker available={available} value={permissions} onChange={setPermissions} myPermissions={myPermissions} />
      {myPermissions && <span className="field-hint">{t('Możesz nadać tylko uprawnienia, które masz sam.')}</span>}
      {error && <div className="auth-error">{error}</div>}
      <div className="inline-actions"><button type="button" className="btn secondary" onClick={onCancel}>{t('Anuluj')}</button><button className="btn primary" disabled={busy}>{t(submitLabel)}</button></div>
    </form>
  );
}

// Dynamic roles of a project or a group: list, create, edit permissions, delete.
// myPermissions: what I may hand out — roles with more than that can't be edited, and only my permissions can be ticked.
export default function RoleEditor({ roles, available, canManage, myPermissions, lockedNames = [], onCreate, onUpdate, onDelete }) {
  const { t, content } = useLanguage();
  const [creating, setCreating] = useState(false);
  const [editingId, setEditingId] = useState(null);

  async function remove(role) {
    if (!window.confirm(`${t('Usunąć rolę')} "${content(role.name)}"?`)) return;
    try { await onDelete(role.id); } catch (err) { window.alert(err.message); }
  }

  return (
    <div className="role-editor">
      {roles.map((role) => {
        const locked = lockedNames.includes(role.name) || (myPermissions && !canGrant(myPermissions, role.permissions));
        if (editingId === role.id) {
          return <div className="role-row" key={role.id}>
            <RoleForm available={available} myPermissions={myPermissions} initial={role} submitLabel="Zapisz"
              onCancel={() => setEditingId(null)}
              onSubmit={async (data) => { await onUpdate(role.id, data); setEditingId(null); }} />
          </div>;
        }
        return <div className="role-row" key={role.id}>
          <div className="role-row-head">
            <strong>{content(role.name)}</strong>
            {canManage && !locked && <div className="task-actions">
              <button type="button" className="ghost" onClick={() => setEditingId(role.id)} aria-label={t('Edytuj')} title={t('Edytuj')}><Pencil size={15} /></button>
              <button type="button" className="ghost danger-ghost" onClick={() => remove(role)} aria-label={t('Usuń')} title={t('Usuń')}><Trash2 size={15} /></button>
            </div>}
          </div>
          <div className="perm-chips">
            {role.permissions.length
              ? role.permissions.map((permission) => <span className="perm-chip" key={permission}>{t(PERMISSION_LABELS[permission] || permission)}</span>)
              : <span className="muted">{t('Tylko podgląd')}</span>}
          </div>
        </div>;
      })}
      {canManage && (creating
        ? <div className="role-row"><RoleForm available={available} myPermissions={myPermissions} submitLabel="Utwórz" onCancel={() => setCreating(false)}
          onSubmit={async (data) => { await onCreate(data); setCreating(false); }} /></div>
        : <button type="button" className="btn secondary" onClick={() => setCreating(true)}><Plus size={15} /> {t('Nowa rola')}</button>)}
    </div>
  );
}
