export function readLocal(key, fallback) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

export function writeLocal(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
  return value;
}

export function makeId(prefix = 'item') {
  return prefix + '_' + crypto.randomUUID();
}

export function getInitials(value = '') {
  return value.trim().split(/\s+/).slice(0, 2).map((part) => part[0] || '').join('').toUpperCase() || 'U';
}
