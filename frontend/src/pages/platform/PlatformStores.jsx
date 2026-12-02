import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { RefreshCw, Eye } from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';

export const PlatformStores = () => {
  const navigate = useNavigate();
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadStores = async (signal) => {
    setLoading(true);
    try {
      const res = await api.get('/platform/stores', signal ? { signal } : undefined);
      setStores(res.data || []);
    } catch (err) {
      if (err?.code !== 'ERR_CANCELED') {
        console.error('Failed to load stores:', err);
      }
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    loadStores(controller.signal);
    return () => controller.abort();
  }, []);

  const handleToggleStatus = async (store) => {
    try {
      await api.put(`/platform/stores/${store.id}/status?is_active=${!store.is_active}`);
      loadStores();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update store status.');
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Registered Platform Stores
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Isolated retail tenants provisioned across StockSense. Inspect store operations, Managers, and Staff.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => loadStores()} icon={RefreshCw}>
          Refresh
        </Button>
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Store &amp; Code</th>
                <th className="px-5 py-3">Primary Manager</th>
                <th className="px-5 py-3">Accounts</th>
                <th className="px-5 py-3">Products</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={6} className="p-8 text-center text-slate-400">Loading stores...</td></tr>
              ) : stores.length === 0 ? (
                <tr><td colSpan={6} className="p-8 text-center text-slate-400">No stores registered yet.</td></tr>
              ) : (
                stores.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                    <td className="px-5 py-3.5">
                      <button
                        type="button"
                        onClick={() => navigate(`/platform/stores/${s.id}`)}
                        className="text-left group"
                      >
                        <div className="font-semibold text-slate-900 dark:text-white group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition">
                          {s.name}
                        </div>
                        <div className="text-[11px] font-mono text-indigo-500">{s.code}</div>
                      </button>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="font-medium text-slate-800 dark:text-slate-200">{s.owner_name}</div>
                      {s.owner_email && <div className="text-[10px] font-mono text-slate-400">{s.owner_email}</div>}
                    </td>
                    <td className="px-5 py-3.5 font-mono">{s.users_count}</td>
                    <td className="px-5 py-3.5 font-mono">{s.products_count}</td>
                    <td className="px-5 py-3.5">
                      <Badge variant={s.is_active ? 'success' : 'danger'} size="sm">
                        {s.is_active ? 'ACTIVE' : 'SUSPENDED'}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-2">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => navigate(`/platform/stores/${s.id}`)}
                          icon={Eye}
                        >
                          Inspect
                        </Button>
                        <Button
                          variant={s.is_active ? 'secondary' : 'primary'}
                          size="sm"
                          onClick={() => handleToggleStatus(s)}
                        >
                          {s.is_active ? 'Suspend' : 'Activate'}
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
