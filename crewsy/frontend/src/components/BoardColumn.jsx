import { Plus } from 'lucide-react';
import TaskCard from './TaskCard';

export default function BoardColumn({
  title,
  count,
  status,
  tasks,
  onDrop,
  onAdd,
}) {
  return (
    <section
      className="board-column"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(e) => onDrop(e, status)}
    >
      <div className="column-head">
        <div>
          <span className={`status-dot ${status}`}></span>
          <strong>{title}</strong>
          <span className="count">{count}</span>
        </div>
        <button className="icon-btn" onClick={() => onAdd(status)}>
          <Plus size={17} />
        </button>
      </div>
      <div className="column-list">
        {tasks.map((t) => (
          <TaskCard key={t.id} task={t} />
        ))}
      </div>
    </section>
  );
}
