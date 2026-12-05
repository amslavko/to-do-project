import { useEffect, useRef, useState } from 'react';
import { Menu, Search, Bell, LogOut, Languages, UserRound } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { getInitials } from '../api/localStore';

// Closes a dropdown when the user clicks somewhere else.
function useOutsideClick(ref, onOutside) {
  useEffect(() => {
    const handler = (event) => { if (ref.current && !ref.current.contains(event.target)) onOutside(); };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, [ref, onOutside]);
}

export default function Header({ project, search, setSearch, toggleSidebar, onLogout, user, account, projectRole, searchResults, onPickTask, onOpenAccount }) {
  const { t, content, language, toggleLanguage } = useLanguage();
  const [menuOpen, setMenuOpen] = useState(false);
  const [resultsOpen, setResultsOpen] = useState(false);
  const menuRef = useRef(null);
  const searchRef = useRef(null);
  useOutsideClick(menuRef, () => setMenuOpen(false));
  useOutsideClick(searchRef, () => setResultsOpen(false));

  // searchResults === null -> the current page filters by itself (task board), no dropdown.
  const showResults = resultsOpen && searchResults && search.trim();
  const statusLabel = { todo: t('Do zrobienia'), in_progress: t('W trakcie'), done: t('Gotowe') };

  return (
    <header className="topbar">
      <button className="icon-btn mobile-only" onClick={toggleSidebar} aria-label={t('Otwórz menu')}><Menu size={20} /></button>
      <div className="crumb"><span className="crumb-muted">{t('Projekty')}</span><span>/</span><strong>{project.name}</strong></div>
      <div className="top-actions">
        <div className="search-wrap" ref={searchRef}>
          <label className="search"><Search size={17} /><input value={search} onFocus={() => setResultsOpen(true)}
            onChange={(event) => { setSearch(event.target.value); setResultsOpen(true); }}
            onKeyDown={(event) => { if (event.key === 'Escape') setResultsOpen(false); }}
            placeholder={t('Szukaj zadań...')} /></label>
          {showResults && <div className="dropdown search-results">
            {searchResults.slice(0, 8).map((task) => <button type="button" className="dropdown-item" key={task.id}
              onClick={() => { setResultsOpen(false); onPickTask(task); }}>
              <span className={`status-dot ${task.status}`} />
              <span className="activity-copy"><strong>{content(task.title)}</strong><span>{statusLabel[task.status]} · {content(task.group)}</span></span>
            </button>)}
            {!searchResults.length && <div className="dropdown-empty">{t('Nic nie znaleziono')}</div>}
            {searchResults.length > 8 && <div className="dropdown-empty">+{searchResults.length - 8} {t('więcej — otwórz Zadania')}</div>}
          </div>}
        </div>
        <button className="icon-btn" aria-label={t('Powiadomienia')} title={t('Powiadomienia')}><Bell size={18} /></button>
        <button className="language-toggle" onClick={toggleLanguage} aria-label={t('Zmień język')} title={t('Zmień język')}><Languages size={16} /><span>{language === 'pl' ? 'EN' : 'PL'}</span></button>
        <div className="user-menu" ref={menuRef}>
          <button type="button" className="avatar avatar-button" title={t('Moje konto')} onClick={() => setMenuOpen((value) => !value)}>{getInitials(user?.username)}</button>
          {menuOpen && <div className="dropdown account-menu">
            <div className="account-head"><div className="avatar">{getInitials(user?.username)}</div>
              <div><strong>{account?.username || user?.username}</strong><span>{account?.email || user?.email}</span></div></div>
            <dl className="account-info">
              <dt>{t('Rola w projekcie')}</dt><dd>{projectRole ? content(projectRole) : '—'}</dd>
              <dt>{t('Projekty')}</dt><dd>{account?.projects_count ?? '—'}</dd>
              <dt>{t('Konto od')}</dt><dd>{account?.created_at ? new Date(account.created_at).toLocaleDateString() : '—'}</dd>
            </dl>
            <button type="button" className="dropdown-item" onClick={() => { setMenuOpen(false); onOpenAccount(); }}><UserRound size={16} /> {t('Moje konto')}</button>
            <button type="button" className="dropdown-item danger-ghost" onClick={onLogout}><LogOut size={16} /> {t('Wyloguj')}</button>
          </div>}
        </div>
      </div>
    </header>
  );
}
