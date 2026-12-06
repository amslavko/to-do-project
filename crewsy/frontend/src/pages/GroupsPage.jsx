import { useState } from 'react';
import { Plus, Trash2, Users, FolderKanban, ArrowUpRight, Settings2 } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { has } from '../permissions';

const palette = ['#58a6ff', '#3fb950', '#bc8cff', '#d29922', '#f85149'];

export default function GroupsPage({ groups, tasks = [], canCreate, onCreate, onDelete, onOpen, onManage }) {
  const { t, content } = useLanguage();
  const [formOpen, setFormOpen] = useState(false);
  const [name, setName] = useState('');
  const [color, setColor] = useState(palette[0]);
  const [error, setError] = useState('');

  function submit(event) {
    event.preventDefault();
    if (!name.trim()) { setError(t('Pole nie może zawierać samych spacji.')); return; }
    if (groups.some((group) => group.name.toLowerCase() === name.trim().toLowerCase())) {
      setError(t('Ta nazwa grupy jest już używana.'));
      return;
    }
    onCreate(name.trim(), color); setName(''); setColor(palette[0]); setError(''); setFormOpen(false);
  }

  function confirmDelete(group) {
    const count = tasks.filter((task) => task.groupId === group.id).length;
    const message = `${t('Czy na pewno chcesz usunąć grupę')} "${content(group.name)}"?\n`
      + `${t('Wszystkie zadania w tej grupie zostaną usunięte.')}${count ? ` (${count})` : ''}`;
    if (window.confirm(message)) onDelete(group.id);
  }

  return (
    <>
      <div className="page-head"><div><span className="eyebrow">{t('Struktura projektu')}</span><h1>{t('Grupy')}</h1><p>{t('Każda grupa ma własną tablicę z zadaniami.')}</p></div>
        {canCreate && <button className="btn primary" onClick={() => setFormOpen((value) => !value)}><Plus size={17} /> {t('Nowa grupa')}</button>}</div>
      {formOpen && <form className="panel inline-create" onSubmit={submit}>
        <label>{t('Nazwa grupy')}<input autoFocus required maxLength={50} value={name} onChange={(event) => { setName(event.target.value); setError(''); }} placeholder={t('Na przykład: Projektowanie')} /></label>
        <label>{t('Kolor')}<span className="color-options">{palette.map((value) => <button key={value} type="button" className={color === value ? 'color-choice selected' : 'color-choice'} style={{ '--choice': value }} onClick={() => setColor(value)} aria-label={t('Wybierz kolor')} />)}</span></label>
        {error && <div className="auth-error" role="alert">{error}</div>}
        <div className="inline-actions"><button type="button" className="btn secondary" onClick={() => { setFormOpen(false); setError(''); }}>{t('Anuluj')}</button><button className="btn primary">{t('Utwórz')}</button></div>
      </form>}
      <div className="group-grid">
        {groups.map((group) => {
          const groupTasks = tasks.filter((task) => task.groupId === group.id);
          const done = groupTasks.filter((task) => task.status === 'done').length;
          return <article className="panel group-card" key={group.id}>
            <div className="group-icon" style={{ color: group.color || 'var(--blue)', background: `${group.color || '#58a6ff'}18` }}>{content(group.name).slice(0, 1).toUpperCase()}</div>
            <div className="group-title"><h2 title={content(group.name)}>{content(group.name)}</h2><span>{groupTasks.length} {t('zadań')} · {done} {t('gotowe')}</span></div>
            {has(group.my_permissions, 'group.delete') && <button className="icon-btn group-delete" onClick={() => confirmDelete(group)} aria-label={t('Usuń grupę')} title={t('Usuń grupę')}><Trash2 size={15} /></button>}
            <div className="group-summary"><span><FolderKanban size={14} /> {groupTasks.filter((task) => task.status === 'in_progress').length} {t('w trakcie')}</span><span><Users size={14} /> {group.members_count ?? 0} {t('uczestników')}</span></div>
            <div className="group-people"><span className="muted">{t('Moja rola')}: {group.my_role ? content(group.my_role) : t('nie należę')}</span></div>
            <div className="inline-actions group-card-actions">
              <button className="btn secondary" onClick={() => onManage(group.id)} title={t('Uczestnicy i role')}><Settings2 size={15} /> {t('Zarządzaj')}</button>
              <button className="btn secondary group-open" onClick={() => onOpen(group.id)}>{t('Otwórz tablicę')} <ArrowUpRight size={15} /></button>
            </div>
          </article>;
        })}
      </div>
      {!groups.length && <div className="empty-state"><FolderKanban size={24} /><strong>{t('Brak grup')}</strong><span>{t('Utwórz pierwszą grupę, aby otrzymać osobną tablicę.')}</span></div>}
    </>
  );
}
