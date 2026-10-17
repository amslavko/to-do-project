import { Menu, Search, Bell } from 'lucide-react';

export default function Header({
  project,
  search,
  setSearch,
  toggleSidebar,
}) {
  return (
    <header className="topbar">
      <button
        className="icon-btn mobile-only"
        onClick={toggleSidebar}
        aria-label="Menu"
      >
        <Menu size={20} />
      </button>
      <div className="crumb">
        <span className="crumb-muted">Projects</span>
        <span>/</span>
        <strong>{project.name}</strong>
      </div>
      <div className="top-actions">
        <label className="search">
          <Search size={17} />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search tasks..."
          />
        </label>
        <button className="icon-btn" aria-label="Notifications">
          <Bell size={18} />
        </button>
        <div className="avatar">AS</div>
      </div>
    </header>
  );
}
