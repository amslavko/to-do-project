import { CalendarDays, MessageSquare, Pencil, Trash2 } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

const colors = { high: 'red', medium: 'yellow', low: 'green' };

export default function TaskCard({ task, onOpen, onEdit, onDelete }) {
  const { t, content, locale } = useLanguage();
  const due = task.due_at ? new Date(task.due_at).toLocaleDateString(locale, { day: 'numeric', month: 'short' }) : t('Bez terminu');
  const priority = task.priority === 'high' ? t('Wysoki') : task.priority === 'low' ? t('Niski') : t('Średni');
  return (
    <article className="task-card" draggable onDragStart={(event) => event.dataTransfer.setData('task', task.id)}>
      <div className="task-top"><span className={`priority ${colors[task.priority] || 'yellow'}`}>{priority}</span>
        <div className="task-actions">
          <button type="button" className="ghost" onClick={() => onEdit(task)} aria-label={t('Edytuj zadanie')} title={t('Edytuj zadanie')}><Pencil size={15} /></button>
          <button type="button" className="ghost danger-ghost" onClick={() => onDelete(task.id)} aria-label={t('Usuń')} title={t('Usuń')}><Trash2 size={15} /></button>
        </div>
      </div>
      <button type="button" className="task-title-button" onClick={() => onOpen(task)}><h3>{content(task.title)}</h3></button>
      {task.description && <p className="task-card-description">{content(task.description)}</p>}
      <div className="task-meta"><span><CalendarDays size={14} />{due}</span><span><MessageSquare size={14} />{task.comments_count ?? 0}</span></div>
      <div className="task-bottom">
        <div className="assignees">{(task.assignees || []).map((person) => <span className="avatar small" key={person.user_id} title={person.username}>{person.username.slice(0, 2).toUpperCase()}</span>)}</div>
        <span className="group-tag">{content(task.group_name || t('Без группы'))}</span>
      </div>
    </article>
  );
}

