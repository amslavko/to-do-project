import { useEffect, useState } from 'react';
import { CalendarDays, Pencil, Trash2, X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { has } from '../permissions';
import TagInput, { AutoTagSuggestions, TagList, addTags } from './TagInput';
import { TaskForecast } from './Forecast';

const NO_GROUP = 'General';

function TaskComments({ taskId, onLoad, onAdd, onDelete, canDelete }) {
  const { t, locale } = useLanguage();
  const [items, setItems] = useState([]);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!onLoad) return;
    let cancelled = false;
    onLoad(taskId).then((list) => { if (!cancelled) setItems(list); })
      .catch((err) => { if (!cancelled) setError(err.message); });
    return () => { cancelled = true; };
    // onLoad is recreated on every App render; reload only when the task changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [taskId]);

  async function submit(event) {
    event.preventDefault();
    if (!text.trim()) return;
    setBusy(true); setError('');
    try {
      const created = await onAdd(taskId, text.trim());
      setItems((list) => [...list, created]);
      setText('');
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  async function remove(comment) {
    if (!window.confirm(t('Usunąć ten komentarz?'))) return;
    try {
      await onDelete(taskId, comment.id);
      setItems((list) => list.filter((item) => item.id !== comment.id));
    } catch (err) { setError(err.message); }
  }

  return (
    <div className="detail-section">
      <span className="detail-label">{t('Komentarze')} ({items.length})</span>
      {items.map((comment) => <div className="detail-description comment-item" key={comment.id}>
        <div className="task-top">
          <small><strong>{comment.user.username}</strong> · {new Date(comment.created_at).toLocaleString(locale)}</small>
          {canDelete?.(comment) && <button type="button" className="ghost danger-ghost" onClick={() => remove(comment)} aria-label={t('Usuń')} title={t('Usuń')}><Trash2 size={14} /></button>}
        </div>
        <div>{comment.content}</div>
      </div>)}
      {error && <div className="auth-error" role="alert">{error}</div>}
      {onAdd && <form onSubmit={submit} className="comment-form">
        <textarea rows="2" maxLength={5000} value={text} onChange={(event) => setText(event.target.value)} placeholder={t('Napisz komentarz...')} />
        <div className="modal-actions"><button className="btn secondary" type="submit" disabled={busy || !text.trim()}>{t('Dodaj komentarz')}</button></div>
      </form>}
    </div>
  );
}

export default function TaskModal({ open, onClose, onSave, initialStatus = 'todo', initialTask = null, initialMode = 'create', initialGroup = '', lockGroup = false, members = [],
  groupOptions = { create: { groups: [], noGroup: true }, edit: { groups: [], noGroup: true } }, tagSuggestions = [],
  onLoadComments, onLoadEstimate, onSuggestTags, onAddComment, onDeleteComment, canDeleteComment, onChangeStatus }) {
  const { t, content, locale } = useLanguage();
  const [mode, setMode] = useState(initialMode);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [priority, setPriority] = useState('medium');
  const [status, setStatus] = useState(initialStatus);
  const [due, setDue] = useState('');
  const [group, setGroup] = useState(initialGroup || NO_GROUP);
  const [assignees, setAssignees] = useState([]);
  const [formError, setFormError] = useState('');
  const [tags, setTags] = useState([]);
  const [tagDraft, setTagDraft] = useState('');
  const [tagError, setTagError] = useState('');

  useEffect(() => {
    if (!open) return;
    setMode(initialMode);
    setTitle(initialTask?.title || '');
    setDescription(initialTask?.description || '');
    setPriority(initialTask?.priority || 'medium');
    setStatus(initialTask?.status || initialStatus);
    setDue(/^\d{4}-\d{2}-\d{2}$/.test(initialTask?.due || '') ? initialTask.due : '');
    setGroup(initialTask ? initialTask.group || NO_GROUP
      : initialGroup || (groupOptions.create.noGroup ? NO_GROUP : groupOptions.create.groups[0]?.name || NO_GROUP));
    setAssignees(initialTask?.assigneeIds || []);
    setTags(initialTask?.tags || []); setTagDraft(''); setTagError('');
  }, [open, initialTask, initialMode, initialStatus, initialGroup]);

  if (!open) return null;
  const statusLabel = { todo: t('Do zrobienia'), in_progress: t('W trakcie'), done: t('Gotowe') };
  const priorityLabel = { low: t('Niski'), medium: t('Średni'), high: t('Wysoki'), critical: t('Krytyczny') };

  function displayDate(value) {
    if (!value) return t('Bez terminu');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return value;
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString(locale, { day: 'numeric', month: 'long', year: 'numeric' });
  }

  const taskPerms = initialTask?.permissions || [];
  const canEdit = has(taskPerms, 'task.edit');
  const canChangeStatus = canEdit || has(taskPerms, 'task.complete');

  if (mode === 'view' && initialTask) {
    const assignedName = initialTask.assigneeNames?.join(', ');
    return (
      <div className="modal-backdrop" onMouseDown={onClose}>
        <section className="modal task-modal task-detail-modal" role="dialog" aria-modal="true" aria-labelledby="task-detail-title" onMouseDown={(event) => event.stopPropagation()}>
          <div className="modal-head"><div><span className="eyebrow">{t('Zadanie')} · {content(initialTask.group || NO_GROUP)}</span><h2 id="task-detail-title">{content(initialTask.title)}</h2></div>
            <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
          <div className="task-detail-badges">
            <span className={`priority ${['high', 'critical'].includes(initialTask.priority) ? 'red' : initialTask.priority === 'low' ? 'green' : 'yellow'}`}>{priorityLabel[initialTask.priority] || t('Średni')} · {t('Priorytet').toLowerCase()}</span>
            {canChangeStatus && onChangeStatus
              ? <select className={`detail-status ${status}`} value={status} aria-label={t('Status')}
                onChange={(event) => { const next = event.target.value; setStatus(next); onChangeStatus(initialTask.id, next); }}>
                <option value="todo">{t('Do zrobienia')}</option><option value="in_progress">{t('W trakcie')}</option><option value="done">{t('Gotowe')}</option>
              </select>
              : <span className={`detail-status ${initialTask.status}`}>{statusLabel[initialTask.status] || initialTask.status}</span>}
          </div>
          {initialTask.tags?.length > 0 && <div className="detail-section"><span className="detail-label">{t('Tagi')}</span><TagList tags={initialTask.tags} /></div>}
          <div className="detail-section"><span className="detail-label">{t('Opis')}</span><div className="detail-description">{content(initialTask.description?.trim() || t('Nie dodano jeszcze opisu.'))}</div></div>
          <div className="task-detail-meta">
            <div><CalendarDays size={16} /><span><small>{t('Termin')}</small><strong>{displayDate(initialTask.due)}</strong></span></div>
            <div><span className="assignees">{initialTask.assignees?.length
              ? initialTask.assignees.map((initials, index) => <span className="avatar small" key={index} title={initialTask.assigneeNames?.[index]}>{initials}</span>)
              : <span className="avatar small">—</span>}</span>
              <span><small>{t(initialTask.assigneeIds?.length > 1 ? 'Wykonawcy' : 'Osoba odpowiedzialna')}</small><strong>{assignedName || t('Nie przypisano')}</strong></span></div>
          </div>
          <TaskForecast taskId={initialTask.id} status={initialTask.status} onLoad={onLoadEstimate} />
          <TaskComments taskId={initialTask.id} onLoad={onLoadComments} onAdd={has(taskPerms, 'comment.write') ? onAddComment : null} onDelete={onDeleteComment} canDelete={canDeleteComment} />
          <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Zamknij')}</button>
            {canEdit && <button type="button" className="btn primary" onClick={() => setMode('edit')}><Pencil size={15} /> {t('Edytuj')}</button>}</div>
        </section>
      </div>
    );
  }

  // Groups where I may put the task (task.create for a new one, task.edit to move an existing one).
  const options = initialTask ? groupOptions.edit : groupOptions.create;
  const currentGroup = initialTask?.groupId ? initialTask.group : NO_GROUP;
  const groupNames = options.groups.map((item) => item.name);
  const showNoGroup = options.noGroup || currentGroup === NO_GROUP;
  if (initialTask && currentGroup !== NO_GROUP && !groupNames.includes(currentGroup)) groupNames.unshift(currentGroup);

  function submit(event) {
    event.preventDefault();
    if (!title.trim()) { setFormError(t('Pole nie może zawierać samych spacji.')); return; }
    // text still in the tag field counts as a tag too
    const tagResult = tagDraft.trim() ? addTags(tags, tagDraft) : { tags, error: '' };
    if (tagResult.error) { setTagError(t(tagResult.error)); return; }
    onSave({ title: title.trim(), description: description.trim(), priority, status, due, tags: tagResult.tags,
      group: lockGroup && initialGroup ? initialGroup : group,
      assigneeIds: assignees,
    }, initialTask?.id);
    onClose();
  }

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <form className="modal task-modal" onSubmit={submit} onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head"><div><span className="eyebrow">{t(initialTask ? 'Edytuj zadanie' : 'Nowe zadanie')}</span><h2>{t(initialTask ? 'Edytuj zadanie' : 'Utwórz zadanie')}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
        <label>{t('Tytuł')}<input autoFocus required maxLength={255} value={title} onChange={(event) => { setTitle(event.target.value); setFormError(''); }} placeholder={t('Co trzeba zrobić?')} /></label>
        {formError && <div className="auth-error" role="alert">{formError}</div>}
        <label>{t('Opis')}<textarea rows="5" maxLength={2000} value={description} onChange={(event) => setDescription(event.target.value)} placeholder={t('Dodaj szczegóły, wymagania i kryteria akceptacji')} />
          <span className="field-hint">{description.length} / 2000</span></label>
        <div className="form-field">{t('Tagi')}
          <TagInput tags={tags} onChange={setTags} draft={tagDraft} onDraftChange={setTagDraft}
            error={tagError} onError={setTagError} suggestions={tagSuggestions} />
          <AutoTagSuggestions title={title} description={description} tags={tags} onLoad={onSuggestTags}
            onAdd={(name) => { const result = addTags(tags, name); if (result.error) setTagError(t(result.error)); else setTags(result.tags); }} /></div>
        <div className="form-grid">
          <label>{t('Priorytet')}<select value={priority} onChange={(event) => setPriority(event.target.value)}><option value="low">{t('Niski')}</option><option value="medium">{t('Średni')}</option><option value="high">{t('Wysoki')}</option><option value="critical">{t('Krytyczny')}</option></select></label>
          <label>{t('Status')}<select value={status} onChange={(event) => setStatus(event.target.value)}><option value="todo">{t('Do zrobienia')}</option><option value="in_progress">{t('W trakcie')}</option><option value="done">{t('Gotowe')}</option></select></label>
          <label>{t('Termin')}<input type="date" value={due} onChange={(event) => setDue(event.target.value)} /></label>
          <label>{t('Grupa')}<select value={lockGroup && initialGroup ? initialGroup : group} disabled={lockGroup} onChange={(event) => setGroup(event.target.value)}>
            {showNoGroup && <option value={NO_GROUP}>{content(NO_GROUP)}</option>}
            {groupNames.map((name) => <option key={name} value={name}>{content(name)}</option>)}</select></label>
          <label className="full-field">{t('Wykonawcy')}
            <select multiple value={assignees} onChange={(event) => setAssignees([...event.target.selectedOptions].map((option) => option.value))}>
              {members.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}
            </select>
            <span className="field-hint">{t('Można wybrać kilka')} (Ctrl + klik)</span></label>
        </div>
        <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>{t('Anuluj')}</button><button className="btn primary" type="submit">{t('Zapisz zadanie')}</button></div>
      </form>
    </div>
  );
}
