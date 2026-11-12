import { Menu, Search, Bell, LogOut, Languages } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

export default function Header({ project, search, setSearch, toggleSidebar, onLogout }) {
  const { t, language, toggleLanguage } = useLanguage();
  return (
    <header className="topbar">
      <button className="icon-btn mobile-only" onClick={toggleSidebar} aria-label={t('Otwórz menu')}><Menu size={20} /></button>
      <div className="crumb"><span className="crumb-muted">{t('Projekty')}</span><span>/</span><strong>{project.name}</strong></div>
      <div className="top-actions">
        <label className="search"><Search size={17} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder={t('Szukaj zadań...')} /></label>
        <button className="icon-btn" aria-label={t('Powiadomienia')} title={t('Powiadomienia')}><Bell size={18} /></button>
        <button className="language-toggle" onClick={toggleLanguage} aria-label={t('Zmień język')} title={t('Zmień język')}><Languages size={16} /><span>{language === 'pl' ? 'RU' : 'PL'}</span></button>
        <button className="icon-btn" aria-label={t('Wyloguj')} title={t('Wyloguj')} onClick={onLogout}><LogOut size={18} /></button>
        <div className="avatar">AS</div>
      </div>
    </header>
  );
}

