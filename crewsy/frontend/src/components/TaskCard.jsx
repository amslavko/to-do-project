import {
  CalendarDays,
  MessageSquare,
  MoreHorizontal,
} from 'lucide-react';

const colors = {
  high: 'red',
  medium: 'yellow',
  low: 'green',
};

export default function TaskCard({ task, onMove }) {
  return (
    <article
      className="task-card"
      draggable
      onDragStart={(e) => e.dataTransfer.setData('task', task.id)}
    >
      <div className="task-top">
        <span className={`priority ${colors[task.priority]}`}>
          {task.priority}
        </span>
        <button className="ghost">
          <MoreHorizontal size={17} />
        </button>
      </div>

      <h3>{task.title}</h3>
      {task.description && <p>{task.description}</p>}

      <div className="task-meta">
        <span>
          <CalendarDays size={14} />
          {task.due}
        </span>
        <span>
          <MessageSquare size={14} />
          {task.comments}
        </span>
      </div>

      <div className="task-bottom">
        <div className="assignees">
          {task.assignees.map((a) => (
            <span className="avatar small" key={a}>
              {a}
            </span>
          ))}
        </div>
        <span className="group-tag">{task.group}</span>
      </div>
    </article>
  );
}
