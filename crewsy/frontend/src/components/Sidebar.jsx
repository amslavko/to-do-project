import { useState } from 'react';
import { LayoutDashboard, KanbanSquare, Users, Layers3, Plus, X, ChevronDown } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { getInitials } from '../api/localStore';

const items = [
  ['overview', 'Przegląd', LayoutDashboard],
  ['board', 'Zadania', KanbanSquare],
  ['groups', 'Grupy', Layers3],
  ['members', 'Uczestnicy', Users],
];

export default function Sidebar({ page, setPage, open, close, project, projects = [], onSelectProject, onCreateProject, user }) {
  const { t } = useLanguage();
  const [projectFormOpen, setProjectFormOpen] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');

  function submitProject(event) {
    event.preventDefault();
    if (!name.trim()) { setError(t('Pole nie może zawierać samych spacji.')); return; }
    onCreateProject(name.trim(), description);
    setName(''); setDescription(''); setError(''); setProjectFormOpen(false); close();
  }

  return (
    <aside className={`sidebar ${open ? 'is-open' : ''}`}>
      <div className="side-head">
        <div className="brand">crewsy<span>.</span></div>
        <button className="icon-btn mobile-only" onClick={close} aria-label={t('Zamknij menu')}><X size={18} /></button>
      </div>
      <div className="side-label">{t('Projekty')}</div>
      <div className="project-switcher">
        {projects.map((item) => <button key={item.id} className={item.id === project.id ? 'project-option selected' : 'project-option'} onClick={() => { onSelectProject(item.id); close(); }}>
          <span className="project-mark">{item.name.slice(0, 1).toUpperCase()}</span><span className="project-option-name">{item.name}</span>
          {item.id === project.id && <ChevronDown size={15} />}
        </button>)}
        <button className="project-add" onClick={() => setProjectFormOpen((value) => !value)}><Plus size={15} /> {t('Utwórz projekt')}</button>
        {projectFormOpen && <form className="project-create-form" onSubmit={submitProject}>
          <input autoFocus required maxLength={60} value={name} onChange={(event) => { setName(event.target.value); setError(''); }} placeholder={t('Nazwa projektu')} />
          <input maxLength={150} value={description} onChange={(event) => setDescription(event.target.value)} placeholder={t('Krótki opis')} />
          {error && <div className="auth-error" role="alert">{error}</div>}
          <div className="inline-actions"><button type="button" className="btn secondary" onClick={() => { setProjectFormOpen(false); setError(''); }}>{t('Anuluj')}</button><button className="btn primary" type="submit">{t('Utwórz')}</button></div>
        </form>}
      </div>
      <nav>{items.map(([id, label, Icon]) => <button key={id} className={page === id ? 'nav-item active' : 'nav-item'} onClick={() => { setPage(id); close(); }}>
        <Icon size={18} /><span>{t(label)}</span>
      </button>)}</nav>
      <div className="side-section">
        <div className="side-label">{t('Przestrzeń robocza')}</div>
        <div className="workspace-caption">{project.description || t('Projekt zespołowy')}</div>
        <button className="nav-item" onClick={() => { setPage('members'); close(); }}><Users size={18} /><span>{t('Role i dostęp')}</span></button>
      </div>
      <div className="side-bottom"><div className="mini-avatar">{getInitials(user?.username)}</div><div className="side-user"><strong title={user?.username}>{user?.username || t('Moje konto')}</strong><span title={user?.email}>{user?.email || ''}</span></div></div>
    </aside>
  );
}

