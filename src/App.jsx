import { useEffect, useMemo, useState } from 'react';
import Layout from './components/Layout';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import ProjectPage from './pages/ProjectPage';
import Dashboard from './pages/Dashboard';
import MembersPage from './pages/MembersPage';
import GroupsPage from './pages/GroupsPage';
import AuthPage from './pages/AuthPage';
import TaskModal from './components/TaskModal';
import { auth } from './api/client';
import { mockProject, mockTasks, mockGroups, mockMembers } from './api/mock';
import { getInitials, makeId, readLocal, writeLocal } from './api/localStore';

const seedTasks = mockTasks.map((task) => ({ ...task, projectId: mockProject.id }));
const seedGroups = mockGroups.map((group) => ({ ...group, projectId: mockProject.id }));
const seedMembers = mockMembers.map((member) => ({ ...member, projectId: mockProject.id }));

export default function App() {
  const [page, setPage] = useState('overview');
  const [projects, setProjects] = useState(() => readLocal('crewsy_projects', [mockProject]));
  const [projectId, setProjectId] = useState(() => readLocal('crewsy_active_project', mockProject.id));
  const [tasks, setTasks] = useState(() => readLocal('crewsy_tasks', seedTasks));
  const [groups, setGroups] = useState(() => readLocal('crewsy_groups', seedGroups));
  const [members, setMembers] = useState(() => readLocal('crewsy_members', seedMembers));
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [activeGroupId, setActiveGroupId] = useState(null);
  const [taskDialog, setTaskDialog] = useState(null);
  const [authenticated, setAuthenticated] = useState(() => Boolean(auth.token()));

  useEffect(() => { writeLocal('crewsy_projects', projects); }, [projects]);
  useEffect(() => { writeLocal('crewsy_active_project', projectId); }, [projectId]);
  useEffect(() => { writeLocal('crewsy_tasks', tasks); }, [tasks]);
  useEffect(() => { writeLocal('crewsy_groups', groups); }, [groups]);
  useEffect(() => { writeLocal('crewsy_members', members); }, [members]);

  const project = projects.find((item) => item.id === projectId) || projects[0] || mockProject;
  const projectTasks = useMemo(() => tasks.filter((task) => task.projectId === project.id), [tasks, project.id]);
  const projectGroups = useMemo(() => groups.filter((group) => group.projectId === project.id), [groups, project.id]);
  const projectMembers = useMemo(() => members.filter((member) => !member.projectId || member.projectId === project.id), [members, project.id]);
  const activeGroup = projectGroups.find((group) => group.id === activeGroupId) || null;

  if (!authenticated) return <AuthPage onAuthenticated={() => setAuthenticated(true)} />;

  const navigate = (nextPage) => {
    if (nextPage !== 'board') setActiveGroupId(null);
    if (nextPage === 'board') setActiveGroupId(null);
    setPage(nextPage);
  };
  const selectProject = (id) => {
    setProjectId(id);
    setActiveGroupId(null);
    setPage('overview');
  };
  const logout = () => {
    auth.clearToken();
    setAuthenticated(false);
  };
  const createProject = (name, description) => {
    const next = { id: makeId('project'), name: name.trim(), description: description.trim() };
    setProjects((items) => [...items, next]);
    setProjectId(next.id);
    setActiveGroupId(null);
    setPage('overview');
  };
  const createTask = (data) => setTasks((items) => [...items, {
    id: makeId('task'), projectId: project.id, description: '', due: '', comments: 0,
    assignees: [], group: activeGroup?.name || projectGroups[0]?.name || 'General', ...data,
  }]);
  const updateTask = (id, patch) => setTasks((items) => items.map((task) => task.id === id ? { ...task, ...patch } : task));
  const deleteTask = (id) => setTasks((items) => items.filter((task) => task.id !== id));
  const saveTask = (data, id) => id ? updateTask(id, data) : createTask(data);
  const openGroup = (id) => {
    setActiveGroupId(id);
    setPage('board');
  };
  const openTask = (task, mode = 'view', status = 'todo', groupName = activeGroup?.name || '') => {
    setTaskDialog({ task, mode, status, groupName });
  };
  const createGroup = (name, color) => setGroups((items) => [...items, {
    id: makeId('group'), projectId: project.id, name: name.trim(), color,
  }]);
  const deleteGroup = (id) => {
    const group = projectGroups.find((item) => item.id === id);
    setGroups((items) => items.filter((item) => item.id !== id));
    if (group) {
      setTasks((items) => items.map((task) => task.projectId === project.id && task.group === group.name ? { ...task, group: 'General' } : task));
      if (activeGroupId === id) {
        setActiveGroupId(null);
        setPage('groups');
      }
    }
  };
  const inviteMember = (name, email, role) => setMembers((items) => [...items, {
    id: makeId('member'), projectId: project.id, name: name.trim(), email: email.trim(),
    role, initials: getInitials(name),
  }]);
  const updateRole = (id, role) => setMembers((items) => items.map((member) => member.id === id ? { ...member, role } : member));
  const removeMember = (id) => setMembers((items) => items.filter((member) => member.id !== id));

  let content;
  if (page === 'overview') content = <Dashboard tasks={projectTasks} groups={projectGroups} members={projectMembers} onOpenTask={(task) => openTask(task, 'view')} />;
  else if (page === 'members') content = <MembersPage members={projectMembers} onInvite={inviteMember} onRoleChange={updateRole} onRemove={removeMember} />;
  else if (page === 'groups') content = <GroupsPage groups={projectGroups} members={projectMembers} tasks={projectTasks} onCreate={createGroup} onDelete={deleteGroup} onOpen={openGroup} />;
  else content = <ProjectPage tasks={projectTasks} setTasks={(updater) => setTasks((items) => {
    const current = items.filter((task) => task.projectId === project.id);
    const next = typeof updater === 'function' ? updater(current) : updater;
    return [...items.filter((task) => task.projectId !== project.id), ...next];
  })} onCreateTask={createTask} onUpdateTask={updateTask} onDeleteTask={deleteTask} onOpenTask={openTask}
    groups={projectGroups} members={projectMembers} search={search} selectedGroup={activeGroup} onExitGroup={() => { setActiveGroupId(null); setPage('groups'); }} />;

  return (
    <Layout>
      <Sidebar page={page} setPage={navigate} open={sidebarOpen} close={() => setSidebarOpen(false)}
        project={project} projects={projects} onSelectProject={selectProject} onCreateProject={createProject} />
      <div className="app-main">
        <Header project={project} search={search} setSearch={setSearch}
          toggleSidebar={() => setSidebarOpen((value) => !value)} onLogout={logout} />
        <main className="page">{content}</main>
      </div>
      <TaskModal key={taskDialog?.task?.id || taskDialog?.mode || 'closed'} open={Boolean(taskDialog)}
        initialTask={taskDialog?.task} initialMode={taskDialog?.mode || 'create'} initialStatus={taskDialog?.status || 'todo'}
        initialGroup={taskDialog?.groupName || activeGroup?.name || ''} lockGroup={Boolean(activeGroup)}
        groups={projectGroups} members={projectMembers} onClose={() => setTaskDialog(null)} onSave={saveTask} />
    </Layout>
  );
}

