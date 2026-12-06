// Human-readable names of backend permissions (Polish; English comes from i18n).
export const PERMISSION_LABELS = {
  'project.edit': 'Edycja projektu',
  'project.delete': 'Usuwanie projektu',
  'role.manage': 'Zarządzanie rolami',
  'member.manage': 'Zarządzanie uczestnikami',
  'invite.create': 'Zapraszanie osób',
  'group.create': 'Tworzenie grup',
  'group.edit': 'Edycja grup',
  'group.delete': 'Usuwanie grup',
  'task.view_all': 'Widzi wszystkie zadania',
  'task.create': 'Tworzenie zadań',
  'task.edit': 'Edycja zadań',
  'task.delete': 'Usuwanie zadań',
  'task.assign': 'Przypisywanie osób',
  'task.complete': 'Zmiana statusu',
  'comment.write': 'Komentowanie',
};

export const has = (permissions, permission) => Boolean(permissions?.includes(permission));

// Can I hand out this set of permissions? Only the ones I have myself (the server checks the same).
export const canGrant = (myPermissions, permissions) => (permissions || []).every((permission) => has(myPermissions, permission));
