import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor: Inject Bearer token and Store context header
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('stocksense_access_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    const storeId = localStorage.getItem('stocksense_current_store_id');
    if (storeId) {
      config.headers['X-Store-Id'] = storeId;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: Handle 401 unauthorized
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      const refreshToken = localStorage.getItem('stocksense_refresh_token');
      if (refreshToken) {
        try {
          const res = await axios.post(`${API_BASE_URL}/auth/refresh`, {
            refresh_token: refreshToken,
          });
          const { access_token, refresh_token: newRefresh } = res.data;
          localStorage.setItem('stocksense_access_token', access_token);
          if (newRefresh) {
            localStorage.setItem('stocksense_refresh_token', newRefresh);
          }
          api.defaults.headers.common.Authorization = `Bearer ${access_token}`;
          originalRequest.headers.Authorization = `Bearer ${access_token}`;
          return api(originalRequest);
        } catch (refreshErr) {
          localStorage.removeItem('stocksense_access_token');
          localStorage.removeItem('stocksense_refresh_token');
          localStorage.removeItem('stocksense_user');
          window.location.href = '/login';
        }
      } else {
        localStorage.removeItem('stocksense_access_token');
        localStorage.removeItem('stocksense_user');
        if (window.location.pathname !== '/login' && window.location.pathname !== '/register') {
          window.location.href = '/login';
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;
