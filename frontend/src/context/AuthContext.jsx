import React, { createContext, useContext, useState, useEffect } from 'react';
import api from '../services/api';

const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('stocksense_user');
    return saved ? JSON.parse(saved) : null;
  });
  const [currentStore, setCurrentStore] = useState(() => {
    const saved = localStorage.getItem('stocksense_current_store');
    return saved ? JSON.parse(saved) : null;
  });
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const initAuth = async () => {
      const token = localStorage.getItem('stocksense_access_token');
      if (token) {
        try {
          const res = await api.get('/auth/me');
          setUser(res.data);
          localStorage.setItem('stocksense_user', JSON.stringify(res.data));

          const storeRes = await api.get('/auth/stores');
          setStores(storeRes.data);

          if (storeRes.data.length > 0) {
            const savedStoreId = localStorage.getItem('stocksense_current_store_id');
            const found = storeRes.data.find((s) => s.id === parseInt(savedStoreId));
            const selected = found || storeRes.data[0];
            setCurrentStore(selected);
            localStorage.setItem('stocksense_current_store', JSON.stringify(selected));
            localStorage.setItem('stocksense_current_store_id', selected.id.toString());
          }
        } catch (err) {
          console.error('Failed to load active user profile:', err);
        }
      }
      setLoading(false);
    };

    initAuth();
  }, []);

  const login = async (username_or_email, password) => {
    const res = await api.post('/auth/login', { username_or_email, password });
    const { access_token, refresh_token, user: userData } = res.data;

    localStorage.setItem('stocksense_access_token', access_token);
    localStorage.setItem('stocksense_refresh_token', refresh_token);
    localStorage.setItem('stocksense_user', JSON.stringify(userData));
    setUser(userData);

    const storeList = userData.stores || [];
    setStores(storeList);
    if (storeList.length > 0) {
      const defaultStore = storeList[0];
      setCurrentStore(defaultStore);
      localStorage.setItem('stocksense_current_store', JSON.stringify(defaultStore));
      localStorage.setItem('stocksense_current_store_id', defaultStore.id.toString());
    }

    return userData;
  };

  const register = async (formData) => {
    const res = await api.post('/auth/register', formData);
    const { access_token, refresh_token, user: userData } = res.data;

    localStorage.setItem('stocksense_access_token', access_token);
    localStorage.setItem('stocksense_refresh_token', refresh_token);
    localStorage.setItem('stocksense_user', JSON.stringify(userData));
    setUser(userData);

    const storeList = userData.stores || [];
    setStores(storeList);
    if (storeList.length > 0) {
      const defaultStore = storeList[0];
      setCurrentStore(defaultStore);
      localStorage.setItem('stocksense_current_store', JSON.stringify(defaultStore));
      localStorage.setItem('stocksense_current_store_id', defaultStore.id.toString());
    }

    return userData;
  };

  const logout = () => {
    localStorage.removeItem('stocksense_access_token');
    localStorage.removeItem('stocksense_refresh_token');
    localStorage.removeItem('stocksense_user');
    localStorage.removeItem('stocksense_current_store');
    localStorage.removeItem('stocksense_current_store_id');
    setUser(null);
    setCurrentStore(null);
    setStores([]);
    window.location.href = '/login';
  };

  const switchStore = (storeObj) => {
    setCurrentStore(storeObj);
    localStorage.setItem('stocksense_current_store', JSON.stringify(storeObj));
    localStorage.setItem('stocksense_current_store_id', storeObj.id.toString());
    window.location.reload();
  };

  const hasRole = (allowedRoles) => {
    if (!user) return false;
    if (user.is_superuser) return true;
    return allowedRoles.includes(user.role);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        stores,
        currentStore,
        loading,
        isAuthenticated: !!user,
        login,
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
