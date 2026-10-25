import { useState } from 'react';
import { X } from 'lucide-react';

export default function TaskModal({
  open,
  onClose,
  onCreate,
  initialStatus = 'todo',
}) {
  const [title, setTitle] = useState('');
  const [priority, setPriority] = useState('medium');

  if (!open) return null;

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <div className="modal" onMouseDown={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <div>
            <span className="eyebrow">New task</span>
            <h2>Create task</h2>
          </div>
          <button className="icon-btn" onClick={onClose}>
            <X />
          </button>
        </div>

        <label>
          Title
          <input
            autoFocus
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="What needs to be done?"
          />
        </label>

        <label>
          Priority
          <select
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
          >
            <option>low</option>
            <option>medium</option>
            <option>high</option>
          </select>
        </label>

        <div className="modal-actions">
          <button className="btn secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn primary"
            disabled={!title.trim()}
            onClick={() => {
              onCreate({ title, priority, status: initialStatus });
              setTitle('');
              onClose();
            }}
          >
            Create task
          </button>
        </div>
      </div>
    </div>
  );
}
