import { useEffect, useState } from 'react';
import { CalendarDays, Pencil, X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

export default function TaskModal({ open, onClose, onSave, initialStatus = 'todo', initialTask = null, initialMode = 'create', initialGroup = '', lockGroup = false, groups = [], members = [], error = '' }) {
  const { t, content, locale } = useLanguage();
  const [mode, setMode] = useState(initialMode);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState('medium');
  const [status, setStatus] = useState(initialStatus);
  const [dueAt, setDueAt] = useState('');
  const [groupId, setGroupId] = useState(initialGroup);
  const [assigneeIds, setAssigneeIds] = useState([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setMode(initialMode);
    setTitle(content(initialTask?.title || ''));
    setDescription(content(initialTask?.description || ''));
    setPriority(initialTask?.priority || 'medium');
    setStatus(initialTask?.status || initialStatus);
    setDueAt(initialTask?.due_at ? new Date(initialTask.due_at).toISOString().slice(0, 10) : '');
    setGroupId(initialTask?.group_id ?? initialGroup ?? '');
    setAssigneeIds(initialTask?.assignees?.map((person) => person.user_id) || []);
    setSaving(false);
  }, [open, initialTask, initialMode, initialStatus, initialGroup, content]);

  if (!open) return null;
  const statusLabel = { todo: t('Do zrobienia'), in_progress: t('W trakcie'), done: t('Gotowe') };
  const priorityLabel = { low: t('Niski'), medium: t('Średni'), high: t('Wysoki') };
  const taskGroup = groups.find((item) => item.id === initialTask?.group_id);
  const assigned = (initialTask?.assignees || []).map((person) => members.find((member) => member.id === person.user_id) || { id: person.user_id, name: person.username, initials: person.username.slice(0, 2).toUpperCase() });

  function displayDate(value) {
    if (!value) return t('Bez terminu');
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(locale, { day: 'numeric', month: 'long', year: 'numeric' });
  }

  if (mode === 'view' && initialTask) {
    return <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="modal task-modal task-detail-modal" role="dialog" aria-modal="true" aria-labelledby="task-detail-title" onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head"><div><span className="eyebrow">{t('Zadanie')} · {content(taskGroup?.name || t('Bez grupy'))}</span><h2 id="task-detail-title">{content(initialTask.title)}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
        <div className="task-detail-badges"><span className={`priority ${initialTask.priority === 'high' ? 'red' : initialTask.priority === 'low' ? 'green' : 'yellow'}`}>{priorityLabel[initialTask.priority] || t('Średni')} · {t('Priorytet').toLowerCase()}</span><span className={`detail-status ${initialTask.status}`}>{statusLabel[initialTask.status] || initialTask.status}</span></div>
        <div className="detail-section"><span className="detail-label">{t('Opis')}</span><div className="detail-description">{content(initialTask.description?.trim() || t('Nie dodano jeszcze opisu.'))}</div></div>
        <div className="task-detail-meta"><div><CalendarDays size={16} /><span><small>{t('Termin')}</small><strong>{displayDate(initialTask.due_at)}</strong></span></div>
          <div><div className="assignees">{assigned.map((member) => <span key={member.id} className="avatar small">{member.initials || member.name.slice(0, 2).toUpperCase()}</span>)}</div><span><small>{t('Wykonawcy')}</small><strong>{assigned.map((member) => member.name).join(', ') || t('Nie przypisano')}</strong></span></div></div>
        <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Zamknij')}</button><button type="button" className="btn primary" onClick={() => setMode('edit')}><Pencil size={15} /> {t('Edytuj')}</button></div>
      </section>
    </div>;
  }

  async function submit(event) {
    event.preventDefault();
    if (!title.trim() || saving) return;
    setSaving(true);
    const payload = {
      title: title.trim(), description: description.trim(),
      group_id: lockGroup && initialGroup ? initialGroup : (groupId || null), priority,
      due_at: dueAt ? new Date(`${dueAt}T12:00:00Z`).toISOString() : null,
      assignee_ids: assigneeIds, status,
    };
    const saved = await onSave(payload, initialTask?.id);
    setSaving(false);
    if (saved !== false) onClose();
  }

  return <div className="modal-backdrop" onMouseDown={onClose}>
    <form className="modal task-modal" onSubmit={submit} onMouseDown={(event) => event.stopPropagation()}>
      <div className="modal-head"><div><span className="eyebrow">{t(initialTask ? 'Edytuj zadanie' : 'Nowe zadanie')}</span><h2>{t(initialTask ? 'Edytuj zadanie' : 'Utwórz zadanie')}</h2></div><button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
      <label>{t('Tytuł')}<input autoFocus required value={title} onChange={(event) => setTitle(event.target.value)} placeholder={t('Co trzeba zrobić?')} /></label>
      <label>{t('Opis')}<textarea rows="5" value={description} onChange={(event) => setDescription(event.target.value)} placeholder={t('Dodaj szczegóły, wymagania i kryteria akceptacji')} /></label>
      {error && <div className="auth-error" role="alert">{error}</div>}
      <div className="form-grid">
        <label>{t('Priorytet')}<select value={priority} onChange={(event) => setPriority(event.target.value)}><option value="low">{t('Niski')}</option><option value="medium">{t('Średni')}</option><option value="high">{t('Wysoki')}</option></select></label>
        <label>{t('Status')}<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="todo">{t('Do zrobienia')}</option><option value="in_progress">{t('W trakcie')}</option><option value="done">{t('Gotowe')}</option></select></label>
        <label>{t('Termin')}<input type="date" value={dueAt} onChange={(event) => setDueAt(event.target.value)} /></label>
        <label>{t('Grupa')}<select value={lockGroup && initialGroup ? initialGroup : groupId} disabled={lockGroup} onChange={(event) => setGroupId(event.target.value)}><option value="">{t('Bez grupy')}</option>{groups.map((item) => <option key={item.id} value={item.id}>{content(item.name)}</option>)}</select></label>
        <label className="full-field">{t('Wykonawcy')}<select multiple value={assigneeIds} onChange={(event) => setAssigneeIds([...event.target.selectedOptions].map((option) => option.value))}>{members.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}</select><small className="field-hint">{t('Можно выбрать несколько')}</small></label>
      </div>
      <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Anuluj')}</button><button className="btn primary" type="submit" disabled={saving}>{saving ? t('Zapisuję…') : t('Zapisz zadanie')}</button></div>
    </form>
  </div>;
}
