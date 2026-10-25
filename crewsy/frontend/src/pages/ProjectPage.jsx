import { useMemo, useState } from 'react';
import { Filter, Plus, SlidersHorizontal } from 'lucide-react';
import BoardColumn from '../components/BoardColumn';
import TaskModal from '../components/TaskModal';

const cols = [
  ['todo', 'To do'],
  ['in_progress', 'In progress'],
  ['done', 'Done'],
];

export default function ProjectPage({
  tasks,
  setTasks,
  groups,
  search,
}) {
  const [modal, setModal] = useState(null);
  const [group, setGroup] = useState('all');

  const filtered = useMemo(
    () =>
      tasks.filter(
        (t) =>
          (!search ||
            `${t.title} ${t.description}`
              .toLowerCase()
              .includes(search.toLowerCase())) &&
          (group === 'all' || t.group === group),
      ),
    [tasks, search, group],
  );

  const move = (e, status) => {
    const id = e.dataTransfer.getData('task');
    setTasks((ts) =>
      ts.map((t) => (t.id === id ? { ...t, status } : t)),
    );
  };

  const create = (data) =>
    setTasks((ts) => [
      ...ts,
      {
        id: crypto.randomUUID(),
        ...data,
        description: '',
        due: '—',
        comments: 0,
        assignees: ['AS'],
        group: 'General',
      },
    ]);

  return (
    <>
      <div className="page-head">
        <div>
          <span className="eyebrow">Project board</span>
          <h1>Tasks</h1>
          <p>
            Keep the team moving. Drag tasks between columns to update status.
          </p>
        </div>
        <button className="btn primary" onClick={() => setModal('todo')}>
          <Plus size={17} />
          New task
        </button>
      </div>

      <div className="toolbar">
        <div className="filters">
          <button className="filter active">
            <SlidersHorizontal size={16} />
            Board
          </button>
          <button className="filter">
            <Filter size={16} />
            Filters
          </button>
          <select
            value={group}
            onChange={(e) => setGroup(e.target.value)}
          >
            <option value="all">All groups</option>
            {groups.map((g) => (
              <option key={g.id}>{g.name}</option>
            ))}
          </select>
        </div>
        <span className="muted">{filtered.length} tasks</span>
      </div>

      <div className="board">
        {cols.map(([status, title]) => (
          <BoardColumn
            key={status}
            title={title}
            status={status}
            count={filtered.filter((t) => t.status === status).length}
            tasks={filtered.filter((t) => t.status === status)}
            onDrop={move}
            onAdd={setModal}
          />
        ))}
      </div>

      <TaskModal
        open={modal !== null}
        initialStatus={modal || 'todo'}
        onClose={() => setModal(null)}
        onCreate={create}
      />
    </>
  );
}
