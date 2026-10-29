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
  list: (projectId, params = '') =>
    api.get(`/projects/${projectId}/tasks${params ? `?${params}` : ''}`),
  get: (id) => api.get(`/tasks/${id}`),
  create: (projectId, body) => api.post(`/projects/${projectId}/tasks`, body),
  update: (id, body) => api.patch(`/tasks/${id}`, body),
  status: (id, status) => api.patch(`/tasks/${id}/status`, { status }),
  remove: (id) => api.delete(`/tasks/${id}`),
};
