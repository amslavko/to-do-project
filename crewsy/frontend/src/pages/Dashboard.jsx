import { Activity, Users } from 'lucide-react';
import Stat from '../components/Stat';

export default function Dashboard({ tasks, groups, members }) {
  const done = tasks.filter((t) => t.status === 'done').length;

  return (
    <>
      <div className="page-head">
        <div>
          <span className="eyebrow">Workspace</span>
          <h1>Overview</h1>
          <p>A quick view of what is happening in your project.</p>
        </div>
      </div>

      <div className="stats-grid">
        <Stat
          label="Open tasks"
          value={tasks.length - done}
          detail="Across all groups"
        />
        <Stat label="Completed" value={done} detail="This project" />
        <Stat label="Members" value={members.length} detail="Active people" />
        <Stat label="Groups" value={groups.length} detail="Task categories" />
      </div>

      <div className="overview-grid">
        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>Recent activity</h2>
              <span>Latest changes in your workspace</span>
            </div>
            <Activity size={18} />
          </div>

          {tasks.slice(0, 5).map((t) => (
            <div className="activity" key={t.id}>
              <span className={`status-dot ${t.status}`}></span>
              <div>
                <strong>{t.title}</strong>
                <span>
                  {t.status.replace('_', ' ')} · {t.group}
                </span>
              </div>
              <small>today</small>
            </div>
          ))}
        </div>

        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>Team</h2>
              <span>People on this project</span>
            </div>
            <Users size={18} />
          </div>

          {members.map((m) => (
            <div className="member-row" key={m.id}>
              <div className="avatar">{m.initials}</div>
              <div>
                <strong>{m.name}</strong>
                <span>{m.role}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </>
  );
}
