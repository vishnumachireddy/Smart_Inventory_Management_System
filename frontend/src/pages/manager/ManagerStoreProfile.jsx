import React, { useState, useEffect } from 'react';
import { Store, Edit2, Check, AlertCircle } from 'lucide-react';
import api from '../../services/api';
import { Button, Badge } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';

export const ManagerStoreProfile = () => {
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);
  const [editingStore, setEditingStore] = useState(null);
  const [message, setMessage] = useState(null);
  const [formData, setFormData] = useState({
    name: '',
    address: '',
    phone: '',
    email: '',
    currency: 'USD',
    tax_rate: '0.08',
  });

  const fetchStores = async () => {
    setLoading(true);
    try {
      const res = await api.get('/auth/manager/stores');
      setStores(res.data || []);
    } catch (err) {
      console.error('Failed to load store profile:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStores();
  }, []);

  const openEditModal = (store) => {
    setEditingStore(store);
    setFormData({
      name: store.name || '',
      address: store.address || '',
      phone: store.phone || '',
      email: store.email || '',
      currency: store.currency || 'USD',
      tax_rate: String(store.tax_rate ?? 0.08),
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!editingStore) return;
    setMessage(null);
    const payload = {
      ...formData,
      email: formData.email || null,
      tax_rate: parseFloat(formData.tax_rate) || 0.08,
    };
    try {
      await api.put(`/auth/stores/${editingStore.id}`, payload);
      setMessage({ type: 'success', text: `Store configuration for '${formData.name}' saved.` });
      setEditingStore(null);
      fetchStores();
    } catch (err) {
      setMessage({ type: 'error', text: err.response?.data?.detail || 'Failed to save store configuration.' });
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
          Store Information &amp; Settings
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          View and update profile details, currency, and tax configuration for your assigned store.
        </p>
      </div>

      {message && (
        <div className={`p-3 rounded-xl text-xs flex items-center gap-2 ${
          message.type === 'success'
            ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/50'
            : 'bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/50'
        }`}>
          {message.type === 'success' ? <Check className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
          <span>{message.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {loading ? (
          <div className="col-span-full py-10 text-center text-xs text-slate-400">Loading store profile...</div>
        ) : (
          stores.map((s) => (
            <div
              key={s.id}
              className="p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle flex flex-col justify-between space-y-4"
            >
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 flex items-center justify-center">
                      <Store className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-slate-900 dark:text-white">{s.name}</h3>
                      <span className="text-[11px] font-mono text-emerald-600 dark:text-emerald-400 font-semibold">{s.code}</span>
                    </div>
                  </div>
                  <Badge variant={s.is_active ? 'success' : 'danger'} size="sm">
                    {s.is_active ? 'ACTIVE' : 'SUSPENDED'}
                  </Badge>
                </div>

                <div className="mt-4 space-y-1.5 text-xs text-slate-600 dark:text-slate-400">
                  <p><span className="font-mono text-[10px] text-slate-400 uppercase mr-1.5">Address:</span>{s.address || '—'}</p>
                  <p><span className="font-mono text-[10px] text-slate-400 uppercase mr-1.5">Email:</span>{s.email || '—'}</p>
                  <p><span className="font-mono text-[10px] text-slate-400 uppercase mr-1.5">Phone:</span>{s.phone || '—'}</p>
                  <p>
                    <span className="font-mono text-[10px] text-slate-400 uppercase mr-1.5">Tax &amp; Currency:</span>
                    {s.currency} • {(Number(s.tax_rate) * 100).toFixed(1)}%
                  </p>
                </div>
              </div>

              <div className="pt-3 border-t border-slate-100 dark:border-white/[0.06] flex justify-end">
                <Button variant="secondary" size="sm" onClick={() => openEditModal(s)} icon={Edit2}>
                  Edit Store Settings
                </Button>
              </div>
            </div>
          ))
        )}
      </div>

      <Modal
        isOpen={Boolean(editingStore)}
        onClose={() => setEditingStore(null)}
        title={`Configure ${editingStore?.name || 'Store'}`}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Store Name *</label>
            <input
              type="text"
              required
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Address</label>
            <input
              type="text"
              value={formData.address}
              onChange={(e) => setFormData({ ...formData, address: e.target.value })}
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Email</label>
              <input
                type="email"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Phone</label>
              <input
                type="text"
                value={formData.phone}
                onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Currency</label>
              <input
                type="text"
                value={formData.currency}
                onChange={(e) => setFormData({ ...formData, currency: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Tax Rate (decimal)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="1"
                value={formData.tax_rate}
                onChange={(e) => setFormData({ ...formData, tax_rate: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              />
            </div>
          </div>

          <div className="pt-2 flex justify-end gap-2">
            <Button variant="ghost" type="button" onClick={() => setEditingStore(null)}>Cancel</Button>
            <Button variant="primary" type="submit">Save Configuration</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
