import { useState } from 'react';
import { Plus, Trash2, Users, FolderKanban, ArrowUpRight } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

const palette = ['#58a6ff', '#3fb950', '#bc8cff', '#d29922', '#f85149'];

export default function GroupsPage({ groups, members, tasks = [], onCreate, onDelete, onOpen }) {
  const { t, content } = useLanguage();
  const [formOpen, setFormOpen] = useState(false);
  const [name, setName] = useState('');
  const [color, setColor] = useState(palette[0]);

  function submit(event) {
    event.preventDefault();
    if (!name.trim()) return;
    if (groups.some((group) => group.name.toLowerCase() === name.trim().toLowerCase())) {
      window.alert(t('Ta nazwa grupy jest już używana.'));
      return;
    }
    onCreate(name, color); setName(''); setColor(palette[0]); setFormOpen(false);
  }

  return (
    <>
      <div className="page-head"><div><span className="eyebrow">{t('Struktura projektu')}</span><h1>{t('Grupy')}</h1><p>{t('Każda grupa ma własną tablicę z zadaniami.')}</p></div>
        <button className="btn primary" onClick={() => setFormOpen((value) => !value)}><Plus size={17} /> {t('Nowa grupa')}</button></div>
      {formOpen && <form className="panel inline-create" onSubmit={submit}>
        <label>{t('Nazwa grupy')}<input autoFocus required value={name} onChange={(event) => setName(event.target.value)} placeholder={t('Na przykład: Projektowanie')} /></label>
        <label>{t('Kolor')}<span className="color-options">{palette.map((value) => <button key={value} type="button" className={color === value ? 'color-choice selected' : 'color-choice'} style={{ '--choice': value }} onClick={() => setColor(value)} aria-label={t('Wybierz kolor')} />)}</span></label>
        <div className="inline-actions"><button type="button" className="btn secondary" onClick={() => setFormOpen(false)}>{t('Anuluj')}</button><button className="btn primary">{t('Utwórz')}</button></div>
      </form>}
      <div className="group-grid">
        {groups.map((group) => {
          const groupTasks = tasks.filter((task) => task.group_id === group.id);
          const assignedIds = new Set(groupTasks.flatMap((task) => (task.assignees || []).map((person) => person.user_id)));
          const groupMembers = members.filter((member) => assignedIds.has(member.id));
          const done = groupTasks.filter((task) => task.status === 'done').length;
          return <article className="panel group-card" key={group.id}>
            <div className="group-icon" style={{ color: group.color || 'var(--blue)', background: `${group.color || '#58a6ff'}18` }}>{content(group.name).slice(0, 1).toUpperCase()}</div>
            <div className="group-title"><h2>{content(group.name)}</h2><span>{groupTasks.length} {t('zadań')} · {done} {t('gotowe')}</span></div>
            <button className="icon-btn group-delete" onClick={() => { if (window.confirm(t('Czy na pewno usunąć tę grupę?'))) onDelete(group.id); }} aria-label={t('Usuń grupę')} title={t('Usuń grupę')}><Trash2 size={15} /></button>
            <div className="group-summary"><span><FolderKanban size={14} /> {groupTasks.filter((task) => task.status === 'in_progress').length} {t('w trakcie')}</span><span><Users size={14} /> {groupMembers.length} {t('uczestników')}</span></div>
            <div className="group-people">{groupMembers.slice(0, 5).map((member) => <span className="avatar small" title={member.name} key={member.id}>{member.initials}</span>)}</div>
            <button className="btn secondary group-open" onClick={() => onOpen(group.id)}>{t('Otwórz tablicę')} <ArrowUpRight size={15} /></button>
          </article>;
        })}
      </div>
      {!groups.length && <div className="empty-state"><FolderKanban size={24} /><strong>{t('Brak grup')}</strong><span>{t('Utwórz pierwszą grupę, aby otrzymać osobną tablicę.')}</span></div>}
    </>
  );
}

