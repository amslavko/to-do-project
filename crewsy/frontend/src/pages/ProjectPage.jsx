import { useMemo, useState } from 'react';
import { ArrowLeft, Plus, Search, SlidersHorizontal } from 'lucide-react';
import BoardColumn from '../components/BoardColumn';
import { useLanguage } from '../i18n/LanguageContext';

const statuses = ['todo', 'in_progress', 'done'];

export default function ProjectPage({ tasks = [], groups = [], members = [], search = '', selectedGroup, onExitGroup, onOpenTask, onStatusChange, onDeleteTask, loading, error, onRetry }) {
  const { t, content } = useLanguage();
  const [groupId, setGroupId] = useState('all');
  const [priority, setPriority] = useState('all');
  const [assigneeId, setAssigneeId] = useState('all');
  const cols = [[statuses[0], t('Do zrobienia')], [statuses[1], t('W trakcie')], [statuses[2], t('Gotowe')]];

  const filtered = useMemo(() => tasks.filter((task) => {
    const text = `${task.title || ''} ${content(task.title || '')} ${task.description || ''} ${content(task.description || '')}`.toLocaleLowerCase();
    const groupMatches = selectedGroup ? task.group_id === selectedGroup.id : groupId === 'all' || (groupId === 'none' ? task.group_id == null : task.group_id === groupId);
    const assigneeMatches = assigneeId === 'all' || (assigneeId === 'none' ? !task.assignees?.length : task.assignees?.some((person) => person.user_id === assigneeId));
    return groupMatches && assigneeMatches && (priority === 'all' || task.priority === priority) && (!search || text.includes(search.toLocaleLowerCase()));
  }), [tasks, search, groupId, priority, assigneeId, selectedGroup, content]);

  const move = (event, status) => {
    const id = event.dataTransfer.getData('task');
    if (id) onStatusChange(id, status);
  };

  return <>
    <div className="page-head">
      <div>
        {selectedGroup ? <button className="back-link" onClick={onExitGroup}><ArrowLeft size={15} /> {t('Wszystkie grupy')}</button> : <span className="eyebrow">{t('Tablica projektu')}</span>}
        <h1>{selectedGroup ? content(selectedGroup.name) : t('Zadania')}</h1>
        <p>{selectedGroup ? t('Osobna tablica grupy z jej zadaniami.') : t('Planuj pracę, przypisuj osoby i śledź postęp.')}</p>
      </div>
      <button className="btn primary" onClick={() => onOpenTask(null, 'create', 'todo', selectedGroup?.id ?? '')}><Plus size={17} /> {t('Nowe zadanie')}</button>
    </div>
    <div className="toolbar">
      <div className="filters">
        <span className="filter active"><SlidersHorizontal size={16} /> {t('Filtry')}</span>
        {selectedGroup ? <span className="group-tag fixed-group">{content(selectedGroup.name)}</span> : <select aria-label={t('Grupa')} value={groupId} onChange={(event) => setGroupId(event.target.value)}>
          <option value="all">{t('Wszystkie grupy')}</option><option value="none">{t('Bez grupy')}</option>{groups.map((item) => <option key={item.id} value={item.id}>{content(item.name)}</option>)}
        </select>}
        <select aria-label={t('Priorytet')} value={priority} onChange={(event) => setPriority(event.target.value)}><option value="all">{t('Wszystkie priorytety')}</option><option value="high">{t('Wysoki')}</option><option value="medium">{t('Średni')}</option><option value="low">{t('Niski')}</option></select>
        <select aria-label={t('Wykonawca')} value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)}><option value="all">{t('Wszyscy wykonawcy')}</option><option value="none">{t('Bez wykonawcy')}</option>{members.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}</select>
      </div>
      <span className="muted"><Search size={14} /> {filtered.length} {t('z')} {tasks.length} {t('zadań')}</span>
    </div>
    {error && <div className="auth-error board-error" role="alert">{error} <button type="button" className="text-btn" onClick={onRetry}>{t('Spróbuj ponownie')}</button></div>}
    {loading ? <div className="board-state" role="status">{t('Ładowanie zadań…')}</div> : <div className="board">
      {cols.map(([status, title]) => {
        const columnTasks = filtered.filter((task) => task.status === status);
        return <BoardColumn key={status} title={title} status={status} count={columnTasks.length} tasks={columnTasks} loading={false}
          onDrop={move} onAdd={(nextStatus) => onOpenTask(null, 'create', nextStatus, selectedGroup?.id ?? '')}
          onOpen={(task) => onOpenTask(task, 'view')} onEdit={(task) => onOpenTask(task, 'edit')}
          onDelete={(id) => { if (window.confirm(t('Czy na pewno usunąć to zadanie?'))) onDeleteTask(id); }} />;
      })}
    </div>}
  </>;
}
