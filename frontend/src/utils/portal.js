export const getUserRole = (user) => {
  if (!user) return null;
  const raw = user?.role?.value || user?.role || '';
  return String(raw).toLowerCase();
};

export const getPortalPrefix = (role) => {
  const r = String(role || '').toLowerCase();
  if (r === 'platform_admin') return '/platform';
  if (r === 'manager') return '/manager';
  if (r === 'staff') return '/staff';
  return '/landing';
};

export const getPortalDashboard = (role) => {
  const r = String(role || '').toLowerCase();
  if (r === 'platform_admin') return '/platform/dashboard';
  if (r === 'manager') return '/manager/dashboard';
  if (r === 'staff') return '/staff/dashboard';
  return '/landing';
};

export const getPortalLoginByPath = (pathname = '') => {
  if (pathname.startsWith('/platform')) return '/platform/login';
  if (pathname.startsWith('/manager')) return '/manager/login';
  if (pathname.startsWith('/staff')) return '/staff/login';
  return '/landing';
};

export const getPortalLoginByRole = (role) => {
  const r = String(role || '').toLowerCase();
  if (r === 'platform_admin') return '/platform/login';
  if (r === 'manager') return '/manager/login';
  if (r === 'staff') return '/staff/login';
  return '/landing';
};
