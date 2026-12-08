import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { FolderKanban } from 'lucide-react';
import Layout from './components/Layout';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import ProjectPage from './pages/ProjectPage';
import Dashboard from './pages/Dashboard';
import MembersPage from './pages/MembersPage';
import GroupsPage from './pages/GroupsPage';
import AuthPage from './pages/AuthPage';
import TaskModal from './components/TaskModal';
import GroupManageModal from './components/GroupManageModal';
import TagManageModal from './components/TagManageModal';
import AccountModal from './components/AccountModal';
import { has } from './permissions';
import {
  auth, projects as projectsApi, groups as groupsApi, tasks as tasksApi,
  invites as invitesApi, comments as commentsApi, recommendations as recommendationsApi, UNAUTHORIZED_EVENT,
} from './api/client';
import { getInitials, readLocal, writeLocal } from './api/localStore';
import { useLanguage } from './i18n/LanguageContext';

const NO_GROUP = 'General';

// Invite links look like  http://localhost:5173/invite/project/<token>  (or /invite/group/<token>).
function inviteFromPath() {
  const match = window.location.pathname.match(/^\/invite\/(project|group)\/([^/]+)\/?$/);
  return match ? { type: match[1], token: decodeURIComponent(match[2]) } : null;
}

function inviteLink(type, token) {
  return `${window.location.origin}/invite/${type}/${encodeURIComponent(token)}`;
}

// The date input works with YYYY-MM-DD, the API with ISO date-time.
const toDueAt = (due) => (due ? `${due}T00:00:00+00:00` : null);

// API task -> the shape the UI components already use.
function toUiTask(task, groupsById, risk = null) {
  const group = task.group_id ? groupsById[task.group_id] : null;
  return {
    id: task.id,
    title: task.title,
    description: task.description || '',
    status: task.status,
    priority: task.priority,
    due: task.due_at ? task.due_at.slice(0, 10) : '',
    comments: task.comments_count || 0,
    assignees: (task.assignees || []).map((item) => getInitials(item.username)),
    assigneeIds: (task.assignees || []).map((item) => item.user_id),
    assigneeNames: (task.assignees || []).map((item) => item.username),
    tags: task.tags || [],
    groupId: task.group_id,
    group: group?.name || NO_GROUP,
    permissions: task.my_permissions || [],
    risk,                                   // step 13: my risk of being late (only on my tasks)
  };
}

function report(error) {
  console.error(error);
  window.alert(error?.message || String(error));
}

export default function App() {
  const { t } = useLanguage();
  const [page, setPage] = useState('overview');
  const [authenticated, setAuthenticated] = useState(() => Boolean(auth.token()));
  const [user, setUser] = useState(() => auth.user());
  const [projects, setProjects] = useState([]);
  const [projectsLoaded, setProjectsLoaded] = useState(false);
  const [projectId, setProjectId] = useState(() => readLocal('crewsy_active_project', null));
  const [projectInfo, setProjectInfo] = useState(null);
  const [roles, setRoles] = useState([]);
  const [rawGroups, setRawGroups] = useState([]);
  const [rawTasks, setRawTasks] = useState([]);
  const [loadingProject, setLoadingProject] = useState(true);
  const [reloadKey, setReloadKey] = useState(0);
  const [projectTags, setProjectTags] = useState([]);
  const [recs, setRecs] = useState(null);          // step 12: {items, has_profile}
  const [mySkills, setMySkills] = useState(null);  // step 12: my own skill profile
  const [risks, setRisks] = useState({});          // step 13: {task_id: risk} — my tasks only
  // The backend has no fields for these, so they stay in this browser only.
  const [groupColors, setGroupColors] = useState(() => readLocal('crewsy_group_colors', {}));
  const [projectNotes, setProjectNotes] = useState(() => readLocal('crewsy_project_descriptions', {}));
  const [pendingInvite, setPendingInvite] = useState(inviteFromPath);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [search, setSearch] = useState('');
  const [activeGroupId, setActiveGroupId] = useState(null);
  const [taskDialog, setTaskDialog] = useState(null);
  const [manageGroupId, setManageGroupId] = useState(null);
  const [accountOpen, setAccountOpen] = useState(false);
  const [tagsOpen, setTagsOpen] = useState(false);
  const [account, setAccount] = useState(null);
  const [permissionCatalog, setPermissionCatalog] = useState({ project: [], group: [] });

  useEffect(() => { writeLocal('crewsy_active_project', projectId); }, [projectId]);
  useEffect(() => { writeLocal('crewsy_group_colors', groupColors); }, [groupColors]);
  useEffect(() => { writeLocal('crewsy_project_descriptions', projectNotes); }, [projectNotes]);

  const resetWorkspace = useCallback(() => {
    setProjects([]); setProjectsLoaded(false); setProjectInfo(null); setRoles([]);
    setRawGroups([]); setRawTasks([]); setActiveGroupId(null); setTaskDialog(null); setPage('overview');
  }, []);

  const logout = useCallback(() => {
    auth.clearToken();
    setUser(null);
    setAuthenticated(false);
    resetWorkspace();
  }, [resetWorkspace]);

  // Expired / invalid token -> back to the sign-in screen.
  useEffect(() => {
    window.addEventListener(UNAUTHORIZED_EVENT, logout);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, logout);
  }, [logout]);

  const loadProjects = useCallback(async () => {
    const list = await projectsApi.list();
    setProjects(list);
    setProjectsLoaded(true);
    return list;
  }, []);

  useEffect(() => {
    if (!authenticated) return;
    loadProjects().catch(report);
    projectsApi.permissions().then(setPermissionCatalog).catch(report);
  }, [authenticated, loadProjects]);

  // Account data for the user menu (projects_count changes when projects change).
  useEffect(() => {
    if (authenticated) auth.me().then(setAccount).catch(() => {});
  }, [authenticated, projects.length]);

  const project = projects.find((item) => item.id === projectId) || projects[0] || null;
  const activeId = project?.id || null;
  const activeIdRef = useRef(activeId);
  activeIdRef.current = activeId;

  // Everything the pages need for the selected project.
  useEffect(() => {
    if (!authenticated || !activeId) return;
    setLoadingProject(true);
    Promise.all([
      projectsApi.get(activeId),
      projectsApi.roles(activeId),
      groupsApi.list(activeId),
      tasksApi.listAll(activeId),
      projectsApi.tags(activeId),
    ]).then(([info, roleList, groupList, taskList, tagList]) => {
      if (activeIdRef.current !== activeId) return;
      setProjectInfo(info); setRoles(roleList); setRawGroups(groupList); setRawTasks(taskList);
      setProjectTags(tagList.map((tag) => tag.name));
    }).catch(report).finally(() => {
      if (activeIdRef.current === activeId) setLoadingProject(false);
    });
  }, [authenticated, activeId, reloadKey]);

  const selectProject = (id) => {
    if (id !== activeId) {
      setProjectInfo(null); setRoles([]); setRawGroups([]); setRawTasks([]); setLoadingProject(true);
    }
    setProjectId(id);
    setActiveGroupId(null);
    setPage('overview');
  };

  // Opened an invite link: show what it is, ask, accept.
  useEffect(() => {
    if (!authenticated || !pendingInvite) return;
    const invite = pendingInvite;
    setPendingInvite(null);
    window.history.replaceState(null, '', '/');
    (async () => {
      const info = await invitesApi.preview(invite.type, invite.token);
      const target = invite.type === 'group' ? `${info.project_name} / ${info.group_name}` : info.project_name;
      if (info.already_member) {
        window.alert(`${t('Jesteś już uczestnikiem')}: ${target}`);
        return;
      }
      const question = `${t('Zaproszenie do')}: ${target}\n${t('Rola')}: ${info.role_name}\n`
        + `${t('Zaprasza')}: ${info.invited_by_username}\n\n${t('Dołączyć?')}`;
      if (!window.confirm(question)) return;
      const result = await invitesApi.accept(invite.type, invite.token);
      await loadProjects();
      setProjectInfo(null); setLoadingProject(true);
      setProjectId(result.project_id);
      setActiveGroupId(null);
      setPage(invite.type === 'group' ? 'groups' : 'overview');
      setReloadKey((value) => value + 1);
    })().catch(report);
  }, [authenticated, pendingInvite, loadProjects, t]);

  const groupsById = useMemo(() => Object.fromEntries(rawGroups.map((group) => [group.id, group])), [rawGroups]);
  const projectGroups = useMemo(() => rawGroups.map((group) => ({ ...group, color: groupColors[group.id] })), [rawGroups, groupColors]);
  const projectTasks = useMemo(() => rawTasks.map((task) => toUiTask(task, groupsById, risks[task.id])), [rawTasks, groupsById, risks]);
  const recsUi = useMemo(() => recs && {
    ...recs, items: recs.items.map((item) => ({ ...item, task: toUiTask(item.task, groupsById) })),
  }, [recs, groupsById]);
  // Tags for hints in the task form: the project's tags (most used first) + any new ones from the board.
  const tagSuggestions = useMemo(() => [...new Set([...projectTags, ...projectTasks.flatMap((task) => task.tags)])], [projectTags, projectTasks]);
  const projectMembers = useMemo(() => (projectInfo?.members || []).map((member) => ({
    id: member.user_id,
    name: member.username,
    email: '',
    role: member.role_name,
    roleId: member.role_id,
    initials: getInitials(member.username),
    isOwner: member.user_id === projectInfo.owner_id,
  })), [projectInfo]);
  const activeGroup = projectGroups.find((group) => group.id === activeGroupId) || null;
  const uiProject = project ? { ...project, description: projectNotes[project.id] || '' } : { id: null, name: '—' };

  const projectPerms = projectInfo?.my_permissions || [];
  const searchResults = useMemo(() => {
    if (page === 'board') return null;            // the board filters itself
    const query = search.trim().toLowerCase();
    if (!query) return [];
    return projectTasks.filter((task) => `${task.title} ${task.description} ${task.tags.map((tag) => `#${tag}`).join(' ')}`.toLowerCase().includes(query));
  }, [page, search, projectTasks]);

  // Another project -> do not show the previous project's recommendations while loading.
  useEffect(() => { setRecs(null); setMySkills(null); setRisks({}); }, [activeId]);

  // Recommendations live on the overview page; reload them when tasks change.
  useEffect(() => {
    if (!authenticated || !activeId || page !== 'overview') return;
    let cancelled = false;
    Promise.all([recommendationsApi.list(activeId), recommendationsApi.mySkills(activeId)])
      .then(([list, skills]) => { if (!cancelled) { setRecs(list); setMySkills(skills); } })
      .catch((error) => { if (!cancelled) { setRecs({ items: [], has_profile: false, error: error.message }); } });
    return () => { cancelled = true; };
  }, [authenticated, activeId, page, rawTasks]);

  // Step 13: "risk of being late" badges on my tasks (board and overview); reload when tasks change.
  useEffect(() => {
    if (!authenticated || !activeId) return;
    let cancelled = false;
    recommendationsApi.risks(activeId)
      .then((data) => { if (!cancelled) setRisks(Object.fromEntries(data.items.map((item) => [item.task_id, item]))); })
      .catch((error) => console.error(error));
    return () => { cancelled = true; };
  }, [authenticated, activeId, rawTasks]);

  if (!authenticated) {
    return <AuthPage onAuthenticated={(nextUser) => { setUser(nextUser); setAuthenticated(true); }} />;
  }

  // ---------- projects ----------
  const navigate = (nextPage) => {
    setActiveGroupId(null);
    setPage(nextPage);
  };
  const createProject = async (name, description) => {
    try {
      const created = await projectsApi.create({ name: name.trim() });
      setProjects((items) => [created, ...items]);
      if (description.trim()) setProjectNotes((notes) => ({ ...notes, [created.id]: description.trim() }));
      selectProject(created.id);
    } catch (error) { report(error); }
  };

  // ---------- tasks ----------
  const groupIdByName = (name) => (name && name !== NO_GROUP
    ? projectGroups.find((group) => group.name === name)?.id || null
    : null);
  const replaceTask = (task) => setRawTasks((items) => items.map((item) => item.id === task.id ? { ...item, ...task } : item));

  const createTask = async (data) => {
    const created = await tasksApi.create(project.id, {
      title: data.title,
      description: data.description || null,
      priority: data.priority,
      due_at: toDueAt(data.due),
      group_id: groupIdByName(data.group),
      assignee_ids: data.assigneeIds || [],
      tags: data.tags || [],
    });
    setRawTasks((items) => [created, ...items]);
    // A new task always starts in "todo" on the server.
    if (data.status && data.status !== 'todo') {
      const changed = await tasksApi.status(created.id, data.status);
      replaceTask(changed);
    }
  };

  const updateTask = async (id, data) => {
    const current = rawTasks.find((task) => task.id === id);
    if (!current) return;
    const ui = toUiTask(current, groupsById);
    const patch = {};
    if (data.title !== ui.title) patch.title = data.title;
    if (data.description !== ui.description) patch.description = data.description || null;
    if (data.priority !== ui.priority) patch.priority = data.priority;
    if (data.status !== ui.status) patch.status = data.status;
    if (data.due !== ui.due) patch.due_at = toDueAt(data.due);
    const sameTags = (a, b) => [...a].sort().join(',') === [...b].sort().join(',');
    if (data.tags && !sameTags(data.tags, ui.tags)) patch.tags = data.tags;
    const groupId = groupIdByName(data.group);
    if (groupId !== (current.group_id || null)) patch.group_id = groupId;
    if (Object.keys(patch).length) replaceTask(await tasksApi.update(id, patch));

    const before = ui.assigneeIds;
    const after = data.assigneeIds || [];
    const removed = before.filter((userId) => !after.includes(userId));
    const added = after.filter((userId) => !before.includes(userId));
    for (const userId of removed) await tasksApi.removeAssignee(id, userId);
    for (const userId of added) await tasksApi.addAssignee(id, userId);
    if (removed.length || added.length) replaceTask(await tasksApi.get(id));
  };

  const refreshProject = () => setReloadKey((value) => value + 1);

  const saveTask = (data, id) => (id ? updateTask(id, data) : createTask(data)).catch(report);

  const moveTask = async (id, status) => {
    const current = rawTasks.find((task) => task.id === id);
    if (!current || current.status === status) return;
    replaceTask({ id, status });
    try {
      replaceTask(await tasksApi.status(id, status));
    } catch (error) {
      replaceTask({ id, status: current.status, completed_at: current.completed_at });
      report(error);
    }
  };

  const takeTask = async (id) => {
    try {
      replaceTask(await tasksApi.take(id));
    } catch (error) { report(error); }
  };

  // A deleted hashtag disappears from every task on the board and from the form hints.
  const removeTagLocally = (name) => {
    setProjectTags((items) => items.filter((item) => item !== name));
    setRawTasks((items) => items.map((task) => (task.tags || []).includes(name)
      ? { ...task, tags: task.tags.filter((item) => item !== name) } : task));
  };

  const deleteTask = async (id) => {
    try {
      await tasksApi.remove(id);
      setRawTasks((items) => items.filter((task) => task.id !== id));
    } catch (error) { report(error); }
  };

  const openGroup = (id) => {
    setActiveGroupId(id);
    setPage('board');
  };
  const openTask = (task, mode = 'view', status = 'todo', groupName = activeGroup?.name || '') => {
    setTaskDialog({ task, mode, status, groupName });
  };

  // ---------- comments ----------
  const bumpComments = (taskId, delta) => setRawTasks((items) => items.map((task) => task.id === taskId
    ? { ...task, comments_count: Math.max(0, (task.comments_count || 0) + delta) } : task));
  const loadComments = async (taskId) => (await commentsApi.list(taskId)).items;
  const addComment = async (taskId, content) => {
    const created = await commentsApi.create(taskId, content);
    bumpComments(taskId, 1);
    return created;
  };
  const deleteComment = async (taskId, commentId) => {
    await commentsApi.remove(commentId);
    bumpComments(taskId, -1);
  };
  const canDeleteComment = (comment) => comment.user.id === user?.id || Boolean(projectInfo?.is_owner);

  // ---------- groups ----------
  const createGroup = async (name, color) => {
    try {
      const created = await groupsApi.create(project.id, name.trim());
      setGroupColors((colors) => ({ ...colors, [created.id]: color }));
      refreshProject();   // reload groups with my role/permissions in the new group
    } catch (error) { report(error); }
  };
  const deleteGroup = async (id) => {
    try {
      await groupsApi.remove(id);
      setRawGroups((items) => items.filter((item) => item.id !== id));
      // The backend deletes the group's tasks together with the group.
      setRawTasks((items) => items.filter((task) => task.group_id !== id));
      if (activeGroupId === id) {
        setActiveGroupId(null);
        setPage('groups');
      }
    } catch (error) { report(error); }
  };
  // Project roles (dynamic): any change may change my own permissions -> reload the project.
  const createProjectRole = async (data) => { await projectsApi.createRole(project.id, data); refreshProject(); };
  const updateProjectRole = async (roleId, data) => { await projectsApi.updateRole(project.id, roleId, data); refreshProject(); };
  const deleteProjectRole = async (roleId) => { await projectsApi.removeRole(project.id, roleId); refreshProject(); };

  const canCreateTask = has(projectPerms, 'task.create') || projectGroups.some((group) => has(group.my_permissions, 'task.create'));
  const groupOptionsFor = (permission) => ({
    groups: projectGroups.filter((group) => has(group.my_permissions, permission)),
    noGroup: has(projectPerms, permission),
  });
  const groupOptions = { create: groupOptionsFor('task.create'), edit: groupOptionsFor('task.edit') };

  // ---------- members ----------
  const createInvite = async (roleId) => {
    const invite = await invitesApi.createProject(project.id, roleId);
    return inviteLink('project', invite.token);
  };
  const updateRole = async (userId, roleId) => {
    try {
      const updated = await projectsApi.changeMemberRole(project.id, userId, roleId);
      setProjectInfo((info) => ({
        ...info,
        members: info.members.map((member) => member.user_id === userId ? updated : member),
      }));
    } catch (error) { report(error); }
  };
  const removeMember = async (userId) => {
    try {
      await projectsApi.removeMember(project.id, userId);
      if (userId === user?.id) {
        setProjectInfo(null); setLoadingProject(true);
        await loadProjects();
        setProjectId(null);
        setPage('overview');
        return;
      }
      setProjectInfo((info) => ({ ...info, members: info.members.filter((member) => member.user_id !== userId) }));
      setRawTasks((items) => items.map((task) => ({
        ...task, assignees: (task.assignees || []).filter((item) => item.user_id !== userId),
      })));
    } catch (error) { report(error); }
  };

  let content;
  if (!projectsLoaded || (project && !projectInfo)) {
    content = <div className="empty-state"><span>{t(loadingProject || !projectsLoaded ? 'Ładowanie...' : 'Nie udało się wczytać projektu.')}</span></div>;
  } else if (!project) {
    content = <div className="empty-state"><FolderKanban size={24} /><strong>{t('Nie masz jeszcze projektów')}</strong>
      <span>{t('Utwórz projekt w menu po lewej stronie lub otwórz link z zaproszeniem.')}</span></div>;
  } else if (page === 'overview') content = <Dashboard tasks={projectTasks} groups={projectGroups} members={projectMembers} onOpenTask={(task) => openTask(task, 'view')}
    recommendations={recsUi} mySkills={mySkills} onTakeTask={takeTask} />;
  else if (page === 'members') content = <MembersPage members={projectMembers} roles={roles} currentUserId={user?.id} myPermissions={projectPerms} onInvite={createInvite} onRoleChange={updateRole} onRemove={removeMember}
    canInvite={has(projectPerms, 'invite.create')} canManageMembers={has(projectPerms, 'member.manage')} canManageRoles={has(projectPerms, 'role.manage')}
    availablePermissions={permissionCatalog.project} onCreateRole={createProjectRole} onUpdateRole={updateProjectRole} onDeleteRole={deleteProjectRole} />;
  else if (page === 'groups') content = <GroupsPage groups={projectGroups} tasks={projectTasks} canCreate={has(projectPerms, 'group.create')}
    onCreate={createGroup} onDelete={deleteGroup} onOpen={openGroup} onManage={setManageGroupId} />;
  else content = <ProjectPage tasks={projectTasks} onMoveTask={moveTask} onDeleteTask={deleteTask} onOpenTask={openTask} canCreate={canCreateTask}
    groups={projectGroups} members={projectMembers} search={search} selectedGroup={activeGroup} onManageGroup={setManageGroupId}
    onManageTags={has(projectPerms, 'task.edit') ? () => setTagsOpen(true) : null}
    onExitGroup={() => { setActiveGroupId(null); setPage('groups'); }} />;

  return (
    <Layout>
      <Sidebar page={page} setPage={navigate} open={sidebarOpen} close={() => setSidebarOpen(false)}
        project={uiProject} projects={projects} onSelectProject={selectProject} onCreateProject={createProject} user={user} />
      <div className="app-main">
        <Header project={uiProject} search={search} setSearch={setSearch} user={user} account={account} projectRole={projectInfo?.my_role}
          searchResults={searchResults} onPickTask={(task) => openTask(task, 'view')} onOpenAccount={() => setAccountOpen(true)}
          toggleSidebar={() => setSidebarOpen((value) => !value)} onLogout={logout} />
        <main className="page">{content}</main>
      </div>
      <TaskModal key={taskDialog?.task?.id || taskDialog?.mode || 'closed'} open={Boolean(taskDialog)}
        initialTask={taskDialog?.task} initialMode={taskDialog?.mode || 'create'} initialStatus={taskDialog?.status || 'todo'}
        initialGroup={taskDialog?.groupName || activeGroup?.name || ''} lockGroup={Boolean(activeGroup)}
        groupOptions={groupOptions} members={projectMembers} tagSuggestions={tagSuggestions} onClose={() => setTaskDialog(null)} onSave={saveTask} onChangeStatus={moveTask}
        onLoadComments={loadComments} onLoadEstimate={tasksApi.estimate} onSuggestTags={(body) => projectsApi.suggestTags(activeId, body)} onAddComment={addComment} onDeleteComment={deleteComment} canDeleteComment={canDeleteComment} />
      {manageGroupId && <GroupManageModal key={manageGroupId} groupId={manageGroupId} projectMembers={projectMembers} available={permissionCatalog.group}
        currentUserId={user?.id} inviteLink={inviteLink} onClose={() => setManageGroupId(null)} onChanged={refreshProject} />}
      {tagsOpen && activeId && <TagManageModal projectId={activeId} onClose={() => setTagsOpen(false)} onDeleted={removeTagLocally} />}
      {accountOpen && <AccountModal account={account} user={user} projectName={project?.name} projectRole={projectInfo?.my_role}
        projectPermissions={projectPerms} groups={projectGroups} onClose={() => setAccountOpen(false)} onLogout={() => { setAccountOpen(false); logout(); }} />}
    </Layout>
  );
}
