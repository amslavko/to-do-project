import { makeId, readLocal, writeLocal } from './localStore';

export const mockProject = { id: 'p1', name: 'CREWSY' };

export const mockGroups = [
  { id: 'g1', project_id: 'p1', name: 'Backend' },
  { id: 'g2', project_id: 'p1', name: 'Frontend' },
  { id: 'g3', project_id: 'p1', name: 'Design' },
];

export const mockMembers = [
  { id: 'u1', name: 'Alex Stone', username: 'alex', email: 'alex@crewsy.app', role: 'Owner', initials: 'AS' },
  { id: 'u2', name: 'Anna Novak', username: 'anna', email: 'anna@crewsy.app', role: 'Editor', initials: 'AN' },
  { id: 'u3', name: 'Mark Lee', username: 'mark', email: 'mark@crewsy.app', role: 'Member', initials: 'ML' },
  { id: 'u4', name: 'Sofia Kim', username: 'sofia', email: 'sofia@crewsy.app', role: 'Member', initials: 'SK' },
];

const user = (user_id) => ({ user_id, username: mockMembers.find((member) => member.id === user_id)?.username || 'user' });
export const mockTasks = [
  { id: 't1', project_id: 'p1', title: 'Set up JWT authentication', description: 'Implement registration and login endpoints.', status: 'todo', priority: 'high', due_at: '2026-11-21T12:00:00Z', group_id: 'g1', assignees: [user('u1'), user('u2')], comments_count: 3, created_by: 'u1', completed_at: null },
  { id: 't2', project_id: 'p1', title: 'Create project board', description: 'Build the main kanban workspace.', status: 'todo', priority: 'medium', due_at: '2026-11-24T12:00:00Z', group_id: 'g2', assignees: [user('u1')], comments_count: 1, created_by: 'u1', completed_at: null },
  { id: 't3', project_id: 'p1', title: 'Design empty states', description: 'Add clear states for empty task lists.', status: 'todo', priority: 'low', due_at: '2026-11-26T12:00:00Z', group_id: 'g3', assignees: [user('u4')], comments_count: 0, created_by: 'u1', completed_at: null },
  { id: 't4', project_id: 'p1', title: 'Task filtering', description: 'Add status, priority and assignee filters.', status: 'in_progress', priority: 'high', due_at: '2026-11-18T12:00:00Z', group_id: 'g2', assignees: [user('u2')], comments_count: 5, created_by: 'u1', completed_at: null },
  { id: 't5', project_id: 'p1', title: 'Project roles', description: 'Implement role permissions.', status: 'in_progress', priority: 'medium', due_at: '2026-11-20T12:00:00Z', group_id: 'g1', assignees: [user('u1'), user('u2')], comments_count: 2, created_by: 'u1', completed_at: null },
  { id: 't6', project_id: 'p1', title: 'Responsive layout', description: 'Make workspace comfortable on smaller screens.', status: 'done', priority: 'medium', due_at: '2026-11-14T12:00:00Z', group_id: 'g2', assignees: [user('u3')], comments_count: 4, created_by: 'u1', completed_at: '2026-11-10T12:00:00Z' },
  { id: 't7', project_id: 'p1', title: 'Color tokens', description: 'Finalize design system variables.', status: 'done', priority: 'low', due_at: '2026-11-12T12:00:00Z', group_id: 'g3', assignees: [user('u4')], comments_count: 1, created_by: 'u1', completed_at: '2026-11-10T12:00:00Z' },
  { id: 't8', project_id: 'p1', title: 'Project-wide notes', description: 'Collect shared decisions for the team.', status: 'todo', priority: 'low', due_at: null, group_id: null, assignees: [], comments_count: 0, created_by: 'u1', completed_at: null },
];

const STORAGE_KEY = 'crewsy_tasks';
const clone = (value) => structuredClone(value);
const seedTasks = () => clone(mockTasks);
const getTasks = () => {
  const saved = readLocal(STORAGE_KEY, null);
  if (!saved) return seedTasks();
  // Ignore the former demo-only shape so the stored data always follows the API contract.
  if (!saved.every((task) => task.project_id && Object.hasOwn(task, 'group_id') && Object.hasOwn(task, 'due_at') && Array.isArray(task.assignees) && task.assignees.every((person) => person.user_id))) {
    writeLocal(STORAGE_KEY, seedTasks());
    return seedTasks();
  }
  return saved;
};

export const mockTaskApi = {
  async list(projectId) {
    return clone(getTasks().filter((task) => task.project_id === projectId));
  },
  async create(projectId, body) {
    const { assignee_ids = [], ...fields } = body;
    const task = { id: makeId('task'), project_id: projectId, created_by: 'u1', status: 'todo', completed_at: null, comments_count: 0, assignees: assignee_ids.map(user), ...fields };
    writeLocal(STORAGE_KEY, [...getTasks(), task]);
    return clone(task);
  },
  async update(id, body) {
    let updated;
    writeLocal(STORAGE_KEY, getTasks().map((task) => {
      if (task.id !== id) return task;
      updated = { ...task, ...body, assignees: (body.assignee_ids ?? task.assignees.map((person) => person.user_id)).map(user) };
      delete updated.assignee_ids;
      return updated;
    }));
    return clone(updated);
  },
  async status(id, status) {
    let updated;
    writeLocal(STORAGE_KEY, getTasks().map((task) => {
      if (task.id !== id) return task;
      updated = { ...task, status, completed_at: status === 'done' ? new Date().toISOString() : null };
      return updated;
    }));
    return clone(updated);
  },
  async remove(id) {
    writeLocal(STORAGE_KEY, getTasks().filter((task) => task.id !== id));
    return { deleted: true };
  },
};
