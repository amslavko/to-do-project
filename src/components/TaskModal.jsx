import { useEffect, useState } from 'react';
import { CalendarDays, Pencil, X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

export default function TaskModal({ open, onClose, onSave, initialStatus = 'todo', initialTask = null, initialMode = 'create', initialGroup = '', lockGroup = false, groups = [], members = [] }) {
  const { t, content, locale } = useLanguage();
  const [mode, setMode] = useState(initialMode);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState('medium');
  const [status, setStatus] = useState(initialStatus);
  const [due, setDue] = useState('');
  const [group, setGroup] = useState(initialGroup || groups[0]?.name || 'General');
  const [assignee, setAssignee] = useState('');

  useEffect(() => {
    if (!open) return;
    setMode(initialMode);
    setTitle(content(initialTask?.title || ''));
    setDescription(content(initialTask?.description || ''));
    setPriority(initialTask?.priority || 'medium');
    setStatus(initialTask?.status || initialStatus);
    setDue(/^\d{4}-\d{2}-\d{2}$/.test(initialTask?.due || '') ? initialTask.due : '');
    setGroup(initialTask?.group || initialGroup || groups[0]?.name || 'General');
    setAssignee(initialTask?.assignees?.[0] || '');
  }, [open, initialTask, initialMode, initialStatus, initialGroup, groups, content]);

  if (!open) return null;
  const statusLabel = { todo: t('Do zrobienia'), in_progress: t('W trakcie'), done: t('Gotowe') };
  const priorityLabel = { low: t('Niski'), medium: t('Średni'), high: t('Wysoki') };

  function displayDate(value) {
    if (!value) return t('Bez terminu');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(locale, { day: 'numeric', month: 'long', year: 'numeric' });
  }

  if (mode === 'view' && initialTask) {
    const assigned = members.find((member) => member.initials === initialTask.assignees?.[0]);
    return (
      <div className="modal-backdrop" onMouseDown={onClose}>
        <section className="modal task-modal task-detail-modal" role="dialog" aria-modal="true" aria-labelledby="task-detail-title" onMouseDown={(event) => event.stopPropagation()}>
          <div className="modal-head"><div><span className="eyebrow">{t('Zadanie')} · {content(initialTask.group || 'General')}</span><h2 id="task-detail-title">{content(initialTask.title)}</h2></div>
            <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
          <div className="task-detail-badges">
            <span className={`priority ${initialTask.priority === 'high' ? 'red' : initialTask.priority === 'low' ? 'green' : 'yellow'}`}>{priorityLabel[initialTask.priority] || t('Średni')} · {t('Priorytet').toLowerCase()}</span>
            <span className={`detail-status ${initialTask.status}`}>{statusLabel[initialTask.status] || initialTask.status}</span>
          </div>
          <div className="detail-section"><span className="detail-label">{t('Opis')}</span><div className="detail-description">{content(initialTask.description?.trim() || t('Nie dodano jeszcze opisu.'))}</div></div>
          <div className="task-detail-meta">
            <div><CalendarDays size={16} /><span><small>{t('Termin')}</small><strong>{displayDate(initialTask.due)}</strong></span></div>
            <div><span className="avatar small">{assigned?.initials || '—'}</span><span><small>{t('Osoba odpowiedzialna')}</small><strong>{assigned?.name || t('Nie przypisano')}</strong></span></div>
          </div>
          <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Zamknij')}</button>
            <button type="button" className="btn primary" onClick={() => setMode('edit')}><Pencil size={15} /> {t('Edytuj')}</button></div>
        </section>
      </div>
    );
  }

  function submit(event) {
    event.preventDefault();
    if (!title.trim()) return;
    onSave({ title: title.trim(), description: description.trim(), priority, status, due,
      group: lockGroup && initialGroup ? initialGroup : group, assignees: assignee ? [assignee] : [],
    }, initialTask?.id);
    onClose();
  }

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <form className="modal task-modal" onSubmit={submit} onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head"><div><span className="eyebrow">{t(initialTask ? 'Edytuj zadanie' : 'Nowe zadanie')}</span><h2>{t(initialTask ? 'Edytuj zadanie' : 'Utwórz zadanie')}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
        <label>{t('Tytuł')}<input autoFocus required value={title} onChange={(event) => setTitle(event.target.value)} placeholder={t('Co trzeba zrobić?')} /></label>
        <label>{t('Opis')}<textarea rows="5" value={description} onChange={(event) => setDescription(event.target.value)} placeholder={t('Dodaj szczegóły, wymagania i kryteria akceptacji')} /></label>
        <div className="form-grid">
          <label>{t('Priorytet')}<select value={priority} onChange={(event) => setPriority(event.target.value)}><option value="low">{t('Niski')}</option><option value="medium">{t('Średni')}</option><option value="high">{t('Wysoki')}</option></select></label>
          <label>{t('Status')}<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="todo">{t('Do zrobienia')}</option><option value="in_progress">{t('W trakcie')}</option><option value="done">{t('Gotowe')}</option></select></label>
          <label>{t('Termin')}<input type="date" value={due} onChange={(event) => setDue(event.target.value)} /></label>
          <label>{t('Grupa')}<select value={lockGroup && initialGroup ? initialGroup : group} disabled={lockGroup} onChange={(event) => setGroup(event.target.value)}>{groups.length ? groups.map((item) => <option key={item.id} value={item.name}>{content(item.name)}</option>) : <option value="General">{content("General")}</option>}</select></label>
          <label className="full-field">{t('Osoba odpowiedzialna')}<select value={assignee} onChange={(event) => setAssignee(event.target.value)}><option value="">{t('Nie przypisano')}</option>{members.map((member) => <option key={member.id} value={member.initials}>{member.name}</option>)}</select></label>
        </div>
        <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Anuluj')}</button><button className="btn primary" type="submit">{t('Zapisz zadanie')}</button></div>
      </form>
    </div>
  );
}


