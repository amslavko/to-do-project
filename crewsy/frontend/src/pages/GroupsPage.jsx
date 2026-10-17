import { Plus } from 'lucide-react';

export default function GroupsPage({ groups, members }) {
  return (
    <>
      <div className="page-head">
        <div>
          <span className="eyebrow">Task categories</span>
          <h1>Groups</h1>
          <p>Organize tasks by team or area of work.</p>
        </div>
        <button className="btn primary">
          <Plus size={17} />
          New group
        </button>
      </div>

      <div className="group-grid">
        {groups.map((g) => (
          <div className="panel group-card" key={g.id}>
            <div className="group-icon">{g.name[0]}</div>
            <div className="group-title">
              <h2>{g.name}</h2>
              <span>{g.taskCount} tasks</span>
            </div>
            <div className="group-people">
              {members.slice(0, 3).map((m) => (
                <span className="avatar small" key={m.id}>
                  {m.initials}
                </span>
              ))}
            </div>
            <button className="text-btn">Open group</button>
          </div>
        ))}
      </div>
    </>
  );
}
