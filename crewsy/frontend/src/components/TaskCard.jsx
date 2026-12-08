import { CalendarDays, MessageSquare, Pencil, Trash2 } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { has } from '../permissions';
import { TagList } from './TagInput';
import { RiskBadge } from './Forecast';

const colors = { critical: 'red', high: 'red', medium: 'yellow', low: 'green' };

export default function TaskCard({ task, onOpen, onEdit, onDelete }) {
  const { t, content, locale } = useLanguage();
  const due = task.due ? new Date(task.due).toLocaleDateString(locale, { day: 'numeric', month: 'short' }) : t('Bez terminu');
  const priority = task.priority === 'critical' ? t('Krytyczny') : task.priority === 'high' ? t('Wysoki') : task.priority === 'low' ? t('Niski') : t('Średni');
  const canEdit = has(task.permissions, 'task.edit');
  const canDelete = has(task.permissions, 'task.delete');
  const canMove = canEdit || has(task.permissions, 'task.complete');
  return (
    <article className={canMove ? 'task-card' : 'task-card locked'} draggable={canMove} onDragStart={(event) => event.dataTransfer.setData('task', task.id)}>
      <div className="task-top"><div className="task-badges"><span className={`priority ${colors[task.priority] || 'yellow'}`}>{priority}</span><RiskBadge task={task} /></div>
        <div className="task-actions">
          {canEdit && <button type="button" className="ghost" onClick={() => onEdit(task)} aria-label={t('Edytuj zadanie')} title={t('Edytuj zadanie')}><Pencil size={15} /></button>}
          {canDelete && <button type="button" className="ghost danger-ghost" onClick={() => onDelete(task.id)} aria-label={t('Usuń')} title={t('Usuń')}><Trash2 size={15} /></button>}
        </div>
      </div>
      <button type="button" className="task-title-button" onClick={() => onOpen(task)}><h3>{content(task.title)}</h3></button>
      {task.description && <p className="task-card-description">{content(task.description)}</p>}
      <TagList tags={task.tags} limit={3} />
      <div className="task-meta"><span><CalendarDays size={14} />{due}</span><button type="button" className="ghost comment-count" onClick={() => onOpen(task)} title={t('Komentarze')}><MessageSquare size={14} />{task.comments || 0}</button></div>
      <div className="task-bottom">
        <div className="assignees">{(task.assignees || []).map((value, index) => <span className="avatar small" key={value + index}>{value}</span>)}</div>
        <span className="group-tag" title={content(task.group || 'General')}>{content(task.group || 'General')}</span>
      </div>
    </article>
  );
}

