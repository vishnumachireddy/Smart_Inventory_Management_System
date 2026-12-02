import axios from 'axios';
import { getPortalLoginByPath } from '../utils/portal';

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
).replace(/\/+$/, '');

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

const getStoredItem = (key) => {
  return localStorage.getItem(key) ?? sessionStorage.getItem(key);
};

const clearAuthStorage = () => {
  const keys = [
    'stocksense_access_token',
    'stocksense_refresh_token',
    'stocksense_user',
    'stocksense_current_store',
    'stocksense_current_store_id',
  ];
  keys.forEach((k) => {
    localStorage.removeItem(k);
    sessionStorage.removeItem(k);
  });
};

// Request interceptor: Inject Bearer token and Store context header
api.interceptors.request.use(
  (config) => {
    const token = getStoredItem('stocksense_access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    const storeId = getStoredItem('stocksense_current_store_id');
    if (storeId) {
      config.headers['X-Store-Id'] = storeId;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: Handle 401 unauthorized cleanly per portal
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const isAuthAttempt =
      originalRequest?.url?.includes('/auth/staff-login') ||
      originalRequest?.url?.includes('/auth/manager-login') ||
      originalRequest?.url?.includes('/auth/platform-login') ||
      originalRequest?.url?.includes('/auth/login');

    if (error.response?.status === 401 && !originalRequest._retry && !isAuthAttempt) {
      originalRequest._retry = true;
      const refreshToken = getStoredItem('stocksense_refresh_token');
      const targetLogin = getPortalLoginByPath(window.location.pathname);

      if (refreshToken) {
        try {
          const res = await axios.post(`${API_BASE_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          const { access_token, refresh_token: newRefresh } = res.data;
          const storage = localStorage.getItem('stocksense_refresh_token') ? localStorage : sessionStorage;
          storage.setItem('stocksense_access_token', access_token);
          if (newRefresh) {
            storage.setItem('stocksense_refresh_token', newRefresh);
          }
          api.defaults.headers.common.Authorization = `Bearer ${access_token}`;
          originalRequest.headers.Authorization = `Bearer ${access_token}`;
          return api(originalRequest);
        } catch (refreshErr) {
          clearAuthStorage();
          window.location.href = targetLogin;
        }
      } else {
        clearAuthStorage();
        const currentPath = window.location.pathname;
        if (!currentPath.endsWith('/login') && currentPath !== '/register' && currentPath !== '/landing' && !currentPath.startsWith('/activate')) {
          window.location.href = targetLogin;
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;
