import { useMemo, useState } from 'react';
import { ArrowLeft, Hash, Plus, SlidersHorizontal, Search, Settings2 } from 'lucide-react';
import BoardColumn from '../components/BoardColumn';
import { useLanguage } from '../i18n/LanguageContext';

export default function ProjectPage({ tasks, onMoveTask, onDeleteTask, groups, members = [], search, onOpenTask, selectedGroup, onExitGroup, canCreate, onManageGroup, onManageTags }) {
  const { t, content } = useLanguage();
  // Filters by group id ('none' = tasks without a group) and assignee — from the task-board PR (#9).
  const [groupId, setGroupId] = useState('all');
  const [priority, setPriority] = useState('all');
  const [assigneeId, setAssigneeId] = useState('all');
  const [tag, setTag] = useState('all');
  const tagOptions = useMemo(() => [...new Set(tasks.flatMap((task) => task.tags || []))].sort(), [tasks]);
  const activeTag = tagOptions.includes(tag) ? tag : 'all';   // the chosen tag may have just been deleted
  const cols = [['todo', t('Do zrobienia')], ['in_progress', t('W trakcie')], ['done', t('Gotowe')]];

  const filtered = useMemo(() => tasks.filter((task) => {
    const searchable = `${task.title} ${content(task.title)} ${task.description} ${content(task.description)} ${(task.tags || []).map((name) => `#${name}`).join(' ')}`.toLowerCase();
    const matchesSearch = !search || searchable.includes(search.toLowerCase());
    const groupMatches = selectedGroup ? task.groupId === selectedGroup.id
      : groupId === 'all' || (groupId === 'none' ? !task.groupId : task.groupId === groupId);
    const assigneeMatches = assigneeId === 'all'
      || (assigneeId === 'none' ? !task.assigneeIds?.length : task.assigneeIds?.includes(assigneeId));
    const tagMatches = activeTag === 'all' || (task.tags || []).includes(activeTag);
    return matchesSearch && groupMatches && assigneeMatches && tagMatches && (priority === 'all' || task.priority === priority);
  }), [tasks, search, groupId, priority, assigneeId, activeTag, selectedGroup, content]);

  const move = (event, status) => {
    const id = event.dataTransfer.getData('task');
    if (id) onMoveTask(id, status);
  };

  return (
    <>
      <div className="page-head">
        <div>
          {selectedGroup ? <button className="back-link" onClick={onExitGroup}><ArrowLeft size={15} /> {t('Wszystkie grupy')}</button> : <span className="eyebrow">{t('Tablica projektu')}</span>}
          <h1 className="long-name" title={selectedGroup ? content(selectedGroup.name) : undefined}>{selectedGroup ? content(selectedGroup.name) : t('Zadania')}</h1>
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
          {selectedGroup ? <span className="group-tag fixed-group" title={content(selectedGroup.name)}>{content(selectedGroup.name)}</span> : <select aria-label={t('Grupa')} value={groupId} onChange={(event) => setGroupId(event.target.value)}>
            <option value="all">{t('Wszystkie grupy')}</option><option value="none">{t('Bez grupy')}</option>
            {groups.map((item) => <option key={item.id} value={item.id}>{content(item.name)}</option>)}</select>}
          <select aria-label={t('Priorytet')} value={priority} onChange={(event) => setPriority(event.target.value)}><option value="all">{t('Wszystkie priorytety')}</option><option value="critical">{t('Krytyczny')}</option><option value="high">{t('Wysoki')}</option><option value="medium">{t('Średni')}</option><option value="low">{t('Niski')}</option></select>
          <select aria-label={t('Wykonawca')} value={assigneeId} onChange={(event) => setAssigneeId(event.target.value)}>
            <option value="all">{t('Wszyscy wykonawcy')}</option><option value="none">{t('Bez wykonawcy')}</option>
            {members.map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}</select>
          {tagOptions.length > 0 && <select aria-label={t('Tagi')} value={activeTag} onChange={(event) => setTag(event.target.value)}>
            <option value="all">{t('Wszystkie tagi')}</option>
            {tagOptions.map((name) => <option key={name} value={name}>#{name}</option>)}</select>}
          {onManageTags && tagOptions.length > 0 && <button type="button" className="filter tag-manage-btn" onClick={onManageTags} title={t('Zarządzaj tagami')}>
            <Hash size={15} /> {t('Zarządzaj tagami')}</button>}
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

