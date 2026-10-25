import { useState } from 'react';
import Layout from './components/Layout';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import ProjectPage from './pages/ProjectPage';
import Dashboard from './pages/Dashboard';
import MembersPage from './pages/MembersPage';
import GroupsPage from './pages/GroupsPage';
import { mockProject, mockTasks, mockGroups, mockMembers } from './api/mock';

export default function App() {
  const [page, setPage] = useState('board');
  const [tasks, setTasks] = useState(mockTasks);
  const [groups] = useState(mockGroups);
  const [members] = useState(mockMembers);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [search, setSearch] = useState('');

  const content =
    page === 'overview' ? (
      <Dashboard tasks={tasks} groups={groups} members={members} />
    ) : page === 'members' ? (
      <MembersPage members={members} />
    ) : page === 'groups' ? (
      <GroupsPage groups={groups} members={members} />
    ) : (
      <ProjectPage
        tasks={tasks}
        setTasks={setTasks}
        groups={groups}
        search={search}
      />
    );

  return (
    <Layout>
      <Sidebar
        page={page}
        setPage={setPage}
        open={sidebarOpen}
        close={() => setSidebarOpen(false)}
        project={mockProject}
      />
      <div className="app-main">
        <Header
          project={mockProject}
          search={search}
          setSearch={setSearch}
          toggleSidebar={() => setSidebarOpen((v) => !v)}
        />
        <main className="page">{content}</main>
      </div>
    </Layout>
  );
}
