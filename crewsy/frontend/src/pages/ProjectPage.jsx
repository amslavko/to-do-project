import { useMemo, useState } from 'react';
import { ArrowLeft, Plus, SlidersHorizontal, Search, Settings2 } from 'lucide-react';
import BoardColumn from '../components/BoardColumn';
import { useLanguage } from '../i18n/LanguageContext';

export default function ProjectPage({ tasks, onMoveTask, onDeleteTask, groups, search, onOpenTask, selectedGroup, onExitGroup, canCreate, onManageGroup }) {
  const { t, content } = useLanguage();
  const [group, setGroup] = useState('all');
  const [priority, setPriority] = useState('all');
  const cols = [['todo', t('Do zrobienia')], ['in_progress', t('W trakcie')], ['done', t('Gotowe')]];

  const filtered = useMemo(() => tasks.filter((task) => {
    const searchable = `${task.title} ${content(task.title)} ${task.description} ${content(task.description)}`.toLowerCase();
    const matchesSearch = !search || searchable.includes(search.toLowerCase());
    const groupFilter = selectedGroup?.name || group;
    return matchesSearch && (groupFilter === 'all' || task.group === groupFilter) && (priority === 'all' || task.priority === priority);
  }), [tasks, search, group, priority, selectedGroup, content]);

  const move = (event, status) => {
    const id = event.dataTransfer.getData('task');
    if (id) onMoveTask(id, status);
  };

  return (
    <>
      <div className="page-head">
        <div>
          {selectedGroup ? <button className="back-link" onClick={onExitGroup}><ArrowLeft size={15} /> {t('Wszystkie grupy')}</button> : <span className="eyebrow">{t('Tablica projektu')}</span>}
          <h1>{selectedGroup ? content(selectedGroup.name) : t('Zadania')}</h1>
          <p>{selectedGroup ? t('Osobna tablica grupy z jej zadaniami.') : t('Planuj pracę, przypisuj osoby i śledź postęp.')}</p>
        </div>
        <div className="inline-actions">
          {selectedGroup && <button className="btn secondary" onClick={() => onManageGroup(selectedGroup.id)}><Settings2 size={16} /> {t('Zarządzaj')}</button>}
          {canCreate && <button className="btn primary" onClick={() => onOpenTask(null, 'create', 'todo', selectedGroup?.name || '')}><Plus size={17} /> {t('Nowe zadanie')}</button>}
        </div>
      </div>
      <div className="toolbar">
        <div className="filters">
          <span className="filter active"><SlidersHorizontal size={16} /> {t('Filtry')}</span>
          {selectedGroup ? <span className="group-tag fixed-group">{content(selectedGroup.name)}</span> : <select value={group} onChange={(event) => setGroup(event.target.value)}><option value="all">{t('Wszystkie grupy')}</option>{groups.map((item) => <option key={item.id} value={item.name}>{content(item.name)}</option>)}</select>}
          <select value={priority} onChange={(event) => setPriority(event.target.value)}><option value="all">{t('Wszystkie priorytety')}</option><option value="critical">{t('Krytyczny')}</option><option value="high">{t('Wysoki')}</option><option value="medium">{t('Średni')}</option><option value="low">{t('Niski')}</option></select>
        </div>
        <span className="muted"><Search size={14} /> {filtered.length} {t('z')} {tasks.length} {t('zadań')}</span>
      </div>
      <div className="board">
        {cols.map(([status, title]) => {
          const columnTasks = filtered.filter((task) => task.status === status);
          return <BoardColumn key={status} title={title} status={status} count={columnTasks.length} tasks={columnTasks}
            onDrop={move} canAdd={canCreate} onAdd={(nextStatus) => onOpenTask(null, 'create', nextStatus, selectedGroup?.name || '')}
            onOpen={(task) => onOpenTask(task, 'view')} onEdit={(task) => onOpenTask(task, 'edit')}
            onDelete={(id) => { if (window.confirm(t('Czy na pewno usunąć to zadanie?'))) onDeleteTask(id); }} />;
        })}
      </div>
    </>
  );
}

