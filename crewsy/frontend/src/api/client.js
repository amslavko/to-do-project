// The Flask application registers its blueprints below /api/*.
// In dev (and in Docker) Vite proxies /api to the backend, see vite.config.js.
const base = import.meta.env.VITE_API_BASE_URL || '/api';
const TOKEN_KEY = 'crewsy_token';
const USER_KEY = 'crewsy_user';

// Fired when the server rejects the token (expired / invalid) — App logs the user out.
export const UNAUTHORIZED_EVENT = 'crewsy:unauthorized';

async function request(path, options = {}) {
  const token = localStorage.getItem(TOKEN_KEY);
  const res = await fetch(`${base}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    if (res.status === 401 && token) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    let message =
      (typeof data?.error === 'string' ? data.error : data?.error?.message) ||
      data?.message ||
      `Request failed: ${res.status}`;
    if (data?.details && typeof data.details === 'object') {
      const details = Object.entries(data.details)
        .map(([field, errors]) => `${field}: ${[].concat(errors).join(', ')}`)
        .join('; ');
      if (details) message = `${message} (${details})`;
    }
    const error = new Error(message);
    error.status = res.status;
    error.data = data;
    throw error;
  }

  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  get: (path) => request(path),
  post: (path, body) =>
    request(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) }),
  patch: (path, body) =>
    request(path, { method: 'PATCH', body: JSON.stringify(body) }),
  delete: (path) => request(path, { method: 'DELETE' }),
};

export const auth = {
  register: (body) => api.post('/auth/register', body),
  login: (body) => api.post('/auth/login', body),
  me: () => api.get('/auth/me'),
  saveSession: ({ token, user }) => {
    localStorage.setItem(TOKEN_KEY, token);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  },
  clearToken: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  },
  token: () => localStorage.getItem(TOKEN_KEY),
  user: () => {
    try { return JSON.parse(localStorage.getItem(USER_KEY)) || null; } catch { return null; }
  },
};

export const projects = {
  list: () => api.get('/projects'),
  get: (id) => api.get(`/projects/${id}`),
  create: (body) => api.post('/projects', body),
  update: (id, body) => api.patch(`/projects/${id}`, body),
  remove: (id) => api.delete(`/projects/${id}`),
  permissions: () => api.get('/projects/permissions'),
  roles: (id) => api.get(`/projects/${id}/roles`),
  tags: (id) => api.get(`/projects/${id}/tags`),
  suggestTags: (id, body) => api.post(`/projects/${id}/tags/suggest`, body),   // step 15: tags from the task text
  deleteTag: (id, tagId) => api.delete(`/projects/${id}/tags/${tagId}`),
  createRole: (id, body) => api.post(`/projects/${id}/roles`, body),
  updateRole: (id, roleId, body) => api.patch(`/projects/${id}/roles/${roleId}`, body),
  removeRole: (id, roleId) => api.delete(`/projects/${id}/roles/${roleId}`),
  changeMemberRole: (id, userId, roleId) => api.patch(`/projects/${id}/members/${userId}`, { role_id: roleId }),
  removeMember: (id, userId) => api.delete(`/projects/${id}/members/${userId}`),
};

export const groups = {
  list: (projectId) => api.get(`/groups/project/${projectId}`),
  get: (id) => api.get(`/groups/${id}`),
  create: (projectId, name) => api.post('/groups', { project_id: projectId, name }),
  update: (id, name) => api.patch(`/groups/${id}`, { name }),
  remove: (id) => api.delete(`/groups/${id}`),
  roles: (id) => api.get(`/groups/${id}/roles`),
  createRole: (id, body) => api.post(`/groups/${id}/roles`, body),
  updateRole: (id, roleId, body) => api.patch(`/groups/${id}/roles/${roleId}`, body),
  removeRole: (id, roleId) => api.delete(`/groups/${id}/roles/${roleId}`),
  addMember: (id, userId, roleId) => api.post(`/groups/${id}/members`, roleId ? { user_id: userId, role_id: roleId } : { user_id: userId }),
  changeMemberRole: (id, userId, roleId) => api.patch(`/groups/${id}/members/${userId}`, { role_id: roleId }),
  removeMember: (id, userId) => api.delete(`/groups/${id}/members/${userId}`),
};

export const invites = {
  createProject: (projectId, roleId) => api.post(`/projects/${projectId}/invites`, roleId ? { role_id: roleId } : {}),
  createGroup: (groupId, roleId) => api.post(`/groups/${groupId}/invites`, roleId ? { role_id: roleId } : {}),
  preview: (type, token) => api.get(`/${type === 'group' ? 'groups' : 'projects'}/invites/${encodeURIComponent(token)}`),
  accept: (type, token) => api.post(`/${type === 'group' ? 'groups' : 'projects'}/invites/${encodeURIComponent(token)}/accept`),
};

export const tasks = {
  list: (projectId, params = '') =>
    api.get(`/projects/${projectId}/tasks${params ? `?${params}` : ''}`),
  // The board needs every task; the API pages by at most 100.
  listAll: async (projectId) => {
    const items = [];
    for (let page = 1; ; page += 1) {
      const data = await tasks.list(projectId, `limit=100&page=${page}`);
      items.push(...data.items);
      if (items.length >= data.total || !data.items.length) return items;
    }
  },
  get: (id) => api.get(`/tasks/${id}`),
  history: (id) => api.get(`/tasks/${id}/history`),
  take: (id) => api.post(`/tasks/${id}/take`),
  estimate: (id) => api.get(`/tasks/${id}/estimate`),   // step 13: how long it takes ME
  create: (projectId, body) => api.post(`/projects/${projectId}/tasks`, body),
  update: (id, body) => api.patch(`/tasks/${id}`, body),
  status: (id, status) => api.patch(`/tasks/${id}/status`, { status }),
  remove: (id) => api.delete(`/tasks/${id}`),
  addAssignee: (id, userId) => api.post(`/tasks/${id}/assignees`, { user_id: userId }),
  removeAssignee: (id, userId) => api.delete(`/tasks/${id}/assignees/${userId}`),
};

export const comments = {
  list: (taskId) => api.get(`/tasks/${taskId}/comments?limit=100`),
  create: (taskId, content) => api.post(`/tasks/${taskId}/comments`, { content }),
  remove: (id) => api.delete(`/comments/${id}`),
};

// Step 12: recommendations and my own skill profile (only mine — nobody sees other people's stats).
export const recommendations = {
  list: (projectId, limit = 5) => api.get(`/projects/${projectId}/recommendations?limit=${limit}`),
  mySkills: (projectId) => api.get(`/projects/${projectId}/me/skills`),
  risks: (projectId) => api.get(`/projects/${projectId}/risks`),   // step 13: risk of being late, my tasks only
};
