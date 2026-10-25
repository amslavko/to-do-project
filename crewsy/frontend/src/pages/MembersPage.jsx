import { UserPlus } from 'lucide-react';

export default function MembersPage({ members }) {
  return (
    <>
      <div className="page-head">
        <div>
          <span className="eyebrow">Project access</span>
          <h1>Members</h1>
          <p>Manage the people who can access this project.</p>
        </div>
        <button className="btn primary">
          <UserPlus size={17} />
          Invite
        </button>
      </div>

      <div className="panel table-panel">
        <div className="table-head">
          <strong>People</strong>
          <span>{members.length} members</span>
        </div>

        {members.map((m) => (
          <div className="table-row" key={m.id}>
            <div className="person">
              <div className="avatar">{m.initials}</div>
              <div>
                <strong>{m.name}</strong>
                <span>{m.email}</span>
              </div>
            </div>
            <span className="role">{m.role}</span>
            <button className="text-btn">Manage</button>
          </div>
        ))}
      </div>
    </>
  );
}
