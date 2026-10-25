import {
  LayoutDashboard,
  KanbanSquare,
  Users,
  Layers3,
  Settings,
  Plus,
  X,
} from 'lucide-react';

const items = [
  ['overview', 'Overview', LayoutDashboard],
  ['board', 'Tasks', KanbanSquare],
  ['groups', 'Groups', Layers3],
  ['members', 'Members', Users],
];

export default function Sidebar({
  page,
  setPage,
  open,
  close,
  project,
}) {
  return (
    <aside className={`sidebar ${open ? 'is-open' : ''}`}>
      <div className="side-head">
        <div className="brand">
          crewsy<span>.</span>
        </div>
        <button className="icon-btn mobile-only" onClick={close}>
          <X size={18} />
        </button>
      </div>

      <div className="project-card">
        <div className="project-mark">C</div>
        <div>
          <strong>{project.name}</strong>
          <span>Personal project</span>
        </div>
      </div>

      <nav>
        {items.map(([id, label, Icon]) => (
          <button
            key={id}
            className={page === id ? 'nav-item active' : 'nav-item'}
            onClick={() => {
              setPage(id);
              close();
            }}
          >
            <Icon size={18} />
            <span>{label}</span>
          </button>
        ))}
      </nav>

      <div className="side-section">
        <div className="side-label">Workspace</div>
        <button className="nav-item">
          <Settings size={18} />
          <span>Settings</span>
        </button>
        <button className="nav-item">
          <Plus size={18} />
          <span>Invite member</span>
        </button>
      </div>

      <div className="side-bottom">
        <div className="mini-avatar">AS</div>
        <div>
          <strong>Alex</strong>
          <span>Owner</span>
        </div>
      </div>
    </aside>
  );
}
