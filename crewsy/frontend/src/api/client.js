import { mockTaskApi } from './mock';

// Step 8: switch to false when the task endpoints are enabled by the backend.
export const USE_TASK_MOCKS = true;

// The Flask application currently registers its blueprints below /api/*.
const base = import.meta.env.VITE_API_BASE_URL || '/api';
const TOKEN_KEY = 'crewsy_token';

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
    throw new Error(
      (typeof data?.error === 'string' ? data.error : data?.error?.message) ||
        data?.message ||
        `Request failed: ${res.status}`,
    );
  }

  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  get: (path) => request(path),
  post: (path, body) =>
    request(path, { method: 'POST', body: JSON.stringify(body) }),
  patch: (path, body) =>
    request(path, { method: 'PATCH', body: JSON.stringify(body) }),
  delete: (path) => request(path, { method: 'DELETE' }),
};

export const auth = {
  register: (body) => api.post('/auth/register', body),
  login: (body) => api.post('/auth/login', body),
  saveToken: (token) => localStorage.setItem(TOKEN_KEY, token),
  clearToken: () => localStorage.removeItem(TOKEN_KEY),
  token: () => localStorage.getItem(TOKEN_KEY),
};

export const projects = {
  list: () => api.get('/projects'),
  get: (id) => api.get(`/projects/${id}`),
  create: (body) => api.post('/projects', body),
  update: (id, body) => api.patch(`/projects/${id}`, body),
  remove: (id) => api.delete(`/projects/${id}`),
};

export const tasks = {
  list: (projectId, params = '') => USE_TASK_MOCKS
    ? mockTaskApi.list(projectId, params)
    : api.get(`/projects/${projectId}/tasks${typeof params === 'string' ? (params ? `?${params}` : '') : ''}`),
  get: (id) => api.get(`/tasks/${id}`),
  create: async (projectId, body) => {
    if (USE_TASK_MOCKS) return mockTaskApi.create(projectId, body);
    const { status = 'todo', ...fields } = body;
    const created = await api.post(`/projects/${projectId}/tasks`, fields);
    if (status !== 'todo') await api.patch(`/tasks/${created.id}/status`, { status });
    return { ...created, status };
  },
  update: async (id, body) => {
    if (USE_TASK_MOCKS) return mockTaskApi.update(id, body);
    const { assignee_ids, ...fields } = body;
    const current = assignee_ids ? await api.get(`/tasks/${id}`) : null;
    const updated = await api.patch(`/tasks/${id}`, fields);
    if (assignee_ids) {
      const before = new Set((current?.assignees || []).map((person) => person.user_id));
      const after = new Set(assignee_ids);
      await Promise.all([
        ...assignee_ids.filter((userId) => !before.has(userId)).map((user_id) => api.post(`/tasks/${id}/assignees`, { user_id })),
        ...(current?.assignees || []).filter((person) => !after.has(person.user_id)).map((person) => api.delete(`/tasks/${id}/assignees/${person.user_id}`)),
      ]);
      return { ...updated, assignees: assignee_ids.map((user_id) => ({ user_id })) };
    }
    return updated;
  },
  status: (id, status) => USE_TASK_MOCKS ? mockTaskApi.status(id, status) : api.patch(`/tasks/${id}/status`, { status }),
  remove: (id) => USE_TASK_MOCKS ? mockTaskApi.remove(id) : api.delete(`/tasks/${id}`),
};
