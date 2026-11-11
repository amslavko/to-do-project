import { useCallback, useEffect, useMemo, useState } from 'react';
import Layout from './components/Layout';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import ProjectPage from './pages/ProjectPage';
import Dashboard from './pages/Dashboard';
import MembersPage from './pages/MembersPage';
import GroupsPage from './pages/GroupsPage';
import AuthPage from './pages/AuthPage';
import TaskModal from './components/TaskModal';
import { useLanguage } from './i18n/LanguageContext';
import { auth, tasks as taskApi } from './api/client';
import { mockProject, mockGroups, mockMembers } from './api/mock';
import { getInitials, makeId, readLocal, writeLocal } from './api/localStore';

const seedGroups = mockGroups.map((group) => ({ ...group, projectId: group.project_id }));
const seedMembers = mockMembers.map((member) => ({ ...member, projectId: mockProject.id }));

export default function App() {
  const { t } = useLanguage();
  const [page, setPage] = useState('overview');
  const [projects, setProjects] = useState(() => readLocal('crewsy_projects', [mockProject]));
  const [projectId, setProjectId] = useState(() => readLocal('crewsy_active_project', mockProject.id));
  const [tasks, setTasks] = useState([]);
  const [tasksLoading, setTasksLoading] = useState(true);
  const [tasksError, setTasksError] = useState('');
  const [groups, setGroups] = useState(() => readLocal('crewsy_groups', seedGroups));
  const [members, setMembers] = useState(() => readLocal('crewsy_members', seedMembers));
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [activeGroupId, setActiveGroupId] = useState(null);
  const [taskDialog, setTaskDialog] = useState(null);
  const [authenticated, setAuthenticated] = useState(() => Boolean(auth.token()));

  useEffect(() => { writeLocal('crewsy_projects', projects); }, [projects]);
  useEffect(() => { writeLocal('crewsy_active_project', projectId); }, [projectId]);
  useEffect(() => { writeLocal('crewsy_groups', groups); }, [groups]);
  useEffect(() => { writeLocal('crewsy_members', members); }, [members]);

  const loadTasks = useCallback(async () => {
    setTasksLoading(true);
    setTasksError('');
    setTasks([]);
    try {
      const result = await taskApi.list(projectId);
      setTasks(Array.isArray(result) ? result : (result?.items || []));
    } catch (error) {
      setTasksError(error.message || t('Nie udało się załadować zadań.'));
    } finally {
      setTasksLoading(false);
    }
  }, [projectId, t]);
  useEffect(() => { loadTasks(); }, [loadTasks]);

  const project = projects.find((item) => item.id === projectId) || projects[0] || mockProject;
  const projectGroups = useMemo(() => groups.filter((group) => group.projectId === project.id), [groups, project.id]);
  const projectTasks = useMemo(() => tasks.map((task) => ({ ...task, group_name: projectGroups.find((group) => group.id === task.group_id)?.name || '' })), [tasks, projectGroups]);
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
  const createTask = async (data) => {
    try { const created = await taskApi.create(project.id, data); setTasks((items) => [...items, created]); setTasksError(''); return true; }
    catch (error) { setTasksError(error.message); return false; }
  };
  const updateTask = async (id, patch) => {
    try { const updated = await taskApi.update(id, patch); setTasks((items) => items.map((task) => task.id === id ? { ...task, ...updated } : task)); setTasksError(''); return true; }
    catch (error) { setTasksError(error.message); return false; }
  };
  const deleteTask = async (id) => {
    try { await taskApi.remove(id); setTasks((items) => items.filter((task) => task.id !== id)); setTasksError(''); }
    catch (error) { setTasksError(error.message); }
  };
  const changeTaskStatus = async (id, status) => {
    try { await taskApi.status(id, status); setTasks((items) => items.map((task) => task.id === id ? { ...task, status, completed_at: status === 'done' ? new Date().toISOString() : null } : task)); setTasksError(''); }
    catch (error) { setTasksError(error.message); }
  };
  const saveTask = (data, id) => id ? updateTask(id, data) : createTask(data);
  const openGroup = (id) => {
    setActiveGroupId(id);
    setPage('board');
  };
  const openTask = (task, mode = 'view', status = 'todo', groupId = activeGroup?.id || '') => {
    setTaskDialog({ task, mode, status, groupId });
  };
  const createGroup = (name, color) => setGroups((items) => [...items, {
    id: makeId('group'), projectId: project.id, name: name.trim(), color,
  }]);
  const deleteGroup = (id) => {
    const group = projectGroups.find((item) => item.id === id);
    setGroups((items) => items.filter((item) => item.id !== id));
    if (group) {
      Promise.all(projectTasks.filter((task) => task.group_id === group.id).map((task) => updateTask(task.id, { group_id: null })));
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
  else content = <ProjectPage tasks={projectTasks} onStatusChange={changeTaskStatus} onDeleteTask={deleteTask} onOpenTask={openTask}
    groups={projectGroups} members={projectMembers} search={search} selectedGroup={activeGroup} loading={tasksLoading} error={tasksError} onRetry={loadTasks} onExitGroup={() => { setActiveGroupId(null); setPage('groups'); }} />;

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
        initialGroup={taskDialog?.groupId ?? activeGroup?.id ?? ''} lockGroup={Boolean(activeGroup)}
        groups={projectGroups} members={projectMembers} error={tasksError} onClose={() => setTaskDialog(null)} onSave={saveTask} />
    </Layout>
  );
}

