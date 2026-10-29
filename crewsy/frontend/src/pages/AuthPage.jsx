import { useState } from 'react';
import { ArrowRight, LockKeyhole, Sparkles } from 'lucide-react';
import { auth as authApi } from '../api/client';
import { useLanguage } from '../i18n/LanguageContext';

export default function AuthPage({ onAuthenticated }) {
  const { t, language, toggleLanguage } = useLanguage();
  const [mode, setMode] = useState('login');
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const registering = mode === 'register';

  async function submit(event) {
    event.preventDefault(); setError(''); setBusy(true);
    try {
      const result = registering
        ? await authApi.register({ username: name.trim(), email: email.trim(), password })
        : await authApi.login({ email: email.trim(), password });
      const token = result?.access_token || result?.token;
      if (!token) throw new Error(t('Serwer nie zwrócił tokenu dostępu.'));
      authApi.saveToken(token);
      onAuthenticated();
    } catch (err) {
      setError(err.message || t('Nie udało się zalogować.'));
    } finally { setBusy(false); }
  }

  function enterDemo() {
    authApi.saveToken('local-demo');
    onAuthenticated();
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-brand-row">
          <div className="auth-brand">crewsy<span>.</span></div>
          <button type="button" className="language-toggle" onClick={toggleLanguage} aria-label={t('Zmień język')}>{language === 'pl' ? 'EN' : 'PL'}</button>
        </div>
        <div className="auth-icon"><LockKeyhole size={20} /></div>
        <span className="eyebrow">{t('Twoje miejsce pracy')}</span>
        <h1>{registering ? t('Utwórz konto') : t('Witaj ponownie')}</h1>
        <p>{registering ? t('Zarejestruj się, aby zacząć pracę z zespołem.') : t('Zaloguj się, aby wrócić do swoich projektów.')}</p>
        <form onSubmit={submit} className="auth-form">
          {registering && <label>{t('Imię i nazwisko')}<input required autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} placeholder={t('Wpisz swoje imię')} /></label>}
          <label>{t('Adres e-mail')}<input required type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="name@example.com" /></label>
          <label>{t('Hasło')}<input required type="password" minLength={6} autoComplete={registering ? 'new-password' : 'current-password'} value={password} onChange={(event) => setPassword(event.target.value)} placeholder={t('Co najmniej 6 znaków')} /></label>
          {error && <div className="auth-error" role="alert">{t(error)}</div>}
          <button className="btn primary auth-submit" type="submit" disabled={busy}>
            {busy ? t(registering ? 'Rejestracja...' : 'Logowanie...') : t(registering ? 'Zarejestruj' : 'Zaloguj się')}
            {!busy && <ArrowRight size={17} />}
          </button>
        </form>
        <div className="auth-switch">
          {registering ? t('Masz już konto?') : t('Nie masz jeszcze konta?')}{' '}
          <button type="button" onClick={() => { setMode(registering ? 'login' : 'register'); setError(''); }}>
            {registering ? t('Zaloguj się') : t('Zarejestruj')}
          </button>
        </div>
        <div className="demo-divider"><span>{t('Lub')}</span></div>
        <button type="button" className="btn secondary demo-button" onClick={enterDemo}><Sparkles size={16} /> {t('Otwórz wersję demo bez serwera')}</button>
        <small className="demo-note">{t('Dane demo są zapisywane tylko w tej przeglądarce.')}</small>
      </section>
    </main>
  );
}


