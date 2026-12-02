import React, { createContext, useContext, useState, useEffect } from 'react';
import api from '../services/api';
import { getPortalLoginByRole, getUserRole } from '../utils/portal';

const AuthContext = createContext();

const getStoredItem = (key) => localStorage.getItem(key) ?? sessionStorage.getItem(key);

const clearAllAuthStorage = () => {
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

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => {
    const saved = getStoredItem('stocksense_user');
    return saved ? JSON.parse(saved) : null;
  });
  const [currentStore, setCurrentStore] = useState(() => {
    const saved = getStoredItem('stocksense_current_store');
    return saved ? JSON.parse(saved) : null;
  });
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const initAuth = async () => {
      const token = getStoredItem('stocksense_access_token');
      if (token) {
        const storage = localStorage.getItem('stocksense_access_token') ? localStorage : sessionStorage;
        try {
          const res = await api.get('/auth/me');
          setUser(res.data);
          storage.setItem('stocksense_user', JSON.stringify(res.data));

          if (res.data?.role === 'platform_admin') {
            setStores([]);
            setCurrentStore(null);
          } else {
            const storeList = Array.isArray(res.data?.stores)
              ? res.data.stores
              : (await api.get('/auth/stores')).data;
            setStores(storeList);

            if (storeList.length > 0) {
              const savedStoreId = getStoredItem('stocksense_current_store_id');
              const found = storeList.find((s) => s.id === parseInt(savedStoreId, 10));
              const selected = found || storeList[0];
              setCurrentStore(selected);
              storage.setItem('stocksense_current_store', JSON.stringify(selected));
              storage.setItem('stocksense_current_store_id', selected.id.toString());
            }
          }
        } catch (err) {
          console.error('Failed to validate active session:', err);
          if (err?.response?.status === 401 || err?.response?.status === 400) {
            clearAllAuthStorage();
            setUser(null);
            setCurrentStore(null);
          }
        }
      }
      setLoading(false);
    };

    initAuth();
  }, []);

  const persistSession = (access_token, refresh_token, userData, rememberMe = true) => {
    clearAllAuthStorage();
    const storage = rememberMe ? localStorage : sessionStorage;
    storage.setItem('stocksense_access_token', access_token);
    storage.setItem('stocksense_refresh_token', refresh_token);
    storage.setItem('stocksense_user', JSON.stringify(userData));
    setUser(userData);

    const storeList = userData.stores || [];
    setStores(storeList);
    if (storeList.length > 0) {
      const defaultStore = storeList[0];
      setCurrentStore(defaultStore);
      storage.setItem('stocksense_current_store', JSON.stringify(defaultStore));
      storage.setItem('stocksense_current_store_id', defaultStore.id.toString());
    }
  };

  const loginPortal = async (username_or_email, password, endpoint, rememberMe = true) => {
    const res = await api.post(endpoint, { username_or_email, password });
    const { access_token, refresh_token, user: userData } = res.data;
    persistSession(access_token, refresh_token, userData, rememberMe);
    return userData;
  };

  const register = async (formData) => {
    const res = await api.post('/auth/register', formData);
    const { access_token, refresh_token, user: userData } = res.data;
    persistSession(access_token, refresh_token, userData, true);
    return userData;
  };

  const logout = () => {
    const activeRole = getUserRole(user);
    const redirectTarget = getPortalLoginByRole(activeRole);
    clearAllAuthStorage();
    setUser(null);
    setCurrentStore(null);
    setStores([]);
    window.location.href = redirectTarget;
  };

  const switchStore = (storeObj) => {
    const storage = localStorage.getItem('stocksense_access_token') ? localStorage : sessionStorage;
    setCurrentStore(storeObj);
    storage.setItem('stocksense_current_store', JSON.stringify(storeObj));
    storage.setItem('stocksense_current_store_id', storeObj.id.toString());
    window.location.reload();
  };

  const hasRole = (allowedRoles) => {
    if (!user) return false;
    const role = getUserRole(user);
    return allowedRoles.includes(role);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        stores,
        currentStore,
        loading,
        isAuthenticated: !!user,
        loginPortal,
        register,
        logout,
        switchStore,
        hasRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => useContext(AuthContext);
