import { Plus } from 'lucide-react';
import TaskCard from './TaskCard';
import { useLanguage } from '../i18n/LanguageContext';

export default function BoardColumn({ title, count, status, tasks, onDrop, onAdd, onOpen, onEdit, onDelete, canAdd = true }) {
  const { t } = useLanguage();
  return (
    <section className="board-column" onDragOver={(event) => event.preventDefault()} onDrop={(event) => onDrop(event, status)}>
      <div className="column-head"><div><span className={`status-dot ${status}`}></span><strong>{title}</strong><span className="count">{count}</span></div>
        {canAdd && <button className="icon-btn" onClick={() => onAdd(status)} aria-label={t('Dodaj zadanie')} title={t('Dodaj zadanie')}><Plus size={17} /></button>}
      </div>
      <div className="column-list">
        {tasks.map((task) => <TaskCard key={task.id} task={task} onOpen={onOpen} onEdit={onEdit} onDelete={onDelete} />)}
        {!tasks.length && <div className="column-empty">{t('Nie znaleziono zadań. Przenieś zadanie tutaj lub utwórz nowe.')}</div>}
      </div>
    </section>
  );
}

