import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  RefreshCw,
  Plus,
  Search,
  Eye,
  Edit2,
  Trash2,
  Check,
  Copy,
  Mail,
  AlertCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';

export const PlatformUsers = () => {
  const [searchParams] = useSearchParams();
  const initialStoreId = searchParams.get('store_id') || '';

  const [users, setUsers] = useState([]);
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);

  const [roleFilter, setRoleFilter] = useState('all');
  const [storeFilter, setStoreFilter] = useState(initialStoreId);
  const [search, setSearch] = useState('');

  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [createdInvite, setCreatedInvite] = useState(null);
  const [copiedUrl, setCopiedUrl] = useState(false);

  // Create Modal
  const [isCreateOpen, setIsCreateOpen] = useState(false);
  const [createForm, setCreateForm] = useState({
    full_name: '',
    username: '',
    email: '',
    role: 'manager',
    store_id: initialStoreId || '',
  });

  // View Modal
  const [viewingUser, setViewingUser] = useState(null);

  // Edit Modal
  const [editingUser, setEditingUser] = useState(null);
  const [editError, setEditError] = useState('');
  const [editForm, setEditForm] = useState({
    full_name: '',
    username: '',
    email: '',
    role: 'staff',
    store_id: '',
    is_active: true,
  });

  const loadData = async (signal) => {
    setLoading(true);
    try {
      const config = signal ? { signal } : undefined;
      const [uRes, sRes] = await Promise.all([
        api.get('/platform/users', config),
        api.get('/platform/stores', config),
      ]);
      const storeList = sRes.data || [];
      setUsers(uRes.data || []);
      setStores(storeList);
      if (!createForm.store_id && storeList.length > 0) {
        const firstActive = storeList.find((s) => s.is_active) || storeList[0];
        setCreateForm((prev) => ({ ...prev, store_id: String(firstActive.id) }));
      }
    } catch (err) {
      if (err?.code !== 'ERR_CANCELED') {
        setErrorMsg(err.response?.data?.detail || 'Failed to load platform accounts.');
      }
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    loadData(controller.signal);
    return () => controller.abort();
  }, []);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const res = await api.post('/platform/users', {
        full_name: createForm.full_name,
        username: createForm.username,
        email: createForm.email,
        role: createForm.role,
        store_id: parseInt(createForm.store_id, 10),
      });
      setIsCreateOpen(false);
      setCreatedInvite(res.data);
      setSuccessMsg(`Created invitation for ${res.data.full_name} (${String(res.data.role).toUpperCase()}).`);
      setCreateForm((prev) => ({
        ...prev,
        full_name: '',
        username: '',
        email: '',
      }));
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to create account.');
    }
  };

  const handleViewUser = async (userId) => {
    setErrorMsg('');
    try {
      const res = await api.get(`/platform/users/${userId}`);
      setViewingUser(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load user details.');
    }
  };

  const openEditModal = (u) => {
    setEditError('');
    setEditingUser(u);
    const assignedStoreId = u.stores?.[0]?.id ? String(u.stores[0].id) : '';
    setEditForm({
      full_name: u.full_name || '',
      username: u.username || '',
      email: u.email || '',
      role: (u.role || 'staff').toLowerCase(),
      store_id: assignedStoreId,
      is_active: Boolean(u.is_active),
    });
  };

  const handleEditUser = async (e) => {
    e.preventDefault();
    if (!editingUser) return;
    setEditError('');
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const payload = {
        full_name: editForm.full_name,
        username: editForm.username,
        email: editForm.email,
        role: editForm.role,
      };
      if (editForm.store_id) {
        payload.store_id = parseInt(editForm.store_id, 10);
      }
      if (!editingUser.requires_password_setup) {
        payload.is_active = Boolean(editForm.is_active);
      }
      await api.put(`/platform/users/${editingUser.id}`, payload);
      setEditingUser(null);
      setSuccessMsg(`Updated account '${editForm.full_name}'.`);
      setTimeout(() => setSuccessMsg(''), 4000);
      loadData();
    } catch (err) {
      setEditError(err.response?.data?.detail || 'Failed to update account.');
    }
  };

  const handleToggleStatus = async (u) => {
    const nextActive = !u.is_active;
    if (!window.confirm(`${nextActive ? 'Activate' : 'Deactivate'} account '${u.full_name}' (${u.email})?`)) {
      return;
    }
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.put(`/platform/users/${u.id}/status?is_active=${nextActive}`);
      setSuccessMsg(`Account '${u.username}' updated to ${nextActive ? 'active' : 'deactivated'}.`);
      setTimeout(() => setSuccessMsg(''), 4000);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update account status.');
    }
  };

  const handleDeleteUser = async (u) => {
    if (
      !window.confirm(
        `Delete ${String(u.role).toUpperCase()} account '${u.full_name}' (@${u.username})?\n\nAccounts with recorded store transactions are deactivated & archived to protect audit integrity.`
      )
    ) {
      return;
    }
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const res = await api.delete(`/platform/users/${u.id}`);
      setSuccessMsg(res.data?.message || `Processed deletion for '${u.username}'.`);
      setTimeout(() => setSuccessMsg(''), 5000);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to delete account.');
    }
  };

  const copyInviteUrl = () => {
    if (!createdInvite?.activation_url) return;
    navigator.clipboard.writeText(createdInvite.activation_url);
    setCopiedUrl(true);
    setTimeout(() => setCopiedUrl(false), 3000);
  };

  const filteredUsers = users.filter((u) => {
    const r = String(u.role || '').toLowerCase();
    if (roleFilter === 'manager' && r !== 'manager') return false;
    if (roleFilter === 'staff' && r !== 'staff') return false;
    if (roleFilter === 'pending' && !u.requires_password_setup) return false;
    if (roleFilter === 'inactive' && (u.is_active || u.requires_password_setup)) return false;

    if (storeFilter) {
      const sid = parseInt(storeFilter, 10);
      if (!u.stores?.some((s) => s.id === sid)) return false;
    }

    if (search.trim()) {
      const q = search.trim().toLowerCase();
      const match =
        u.full_name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        u.username.toLowerCase().includes(q);
      if (!match) return false;
    }
    return true;
  });

  const activeStores = stores.filter((s) => s.is_active);

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Platform Accounts &amp; Team Directory
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Create, inspect, reassign stores, manage roles (Manager / Staff), and govern accounts across all StockSense tenants.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => loadData()} icon={RefreshCw}>
            Refresh
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setErrorMsg('');
              setIsCreateOpen(true);
            }}
            icon={Plus}
          >
            Create Account
          </Button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300 font-medium">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {successMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-300 font-medium">
          <Check className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {createdInvite?.activation_url && (
        <div className="p-4 rounded-xl bg-indigo-50 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800/50 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-indigo-900 dark:text-indigo-200 flex items-center gap-1.5">
              <Mail className="w-4 h-4 text-indigo-500" />
              Single-Use Activation Link for {createdInvite.full_name} ({String(createdInvite.role).toUpperCase()})
            </span>
            <button
              type="button"
              onClick={copyInviteUrl}
              className="flex items-center gap-1 font-mono text-indigo-600 dark:text-indigo-400 font-semibold hover:underline"
            >
              {copiedUrl ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copiedUrl ? 'Copied' : 'Copy Link'}</span>
            </button>
          </div>
          <div className="p-2.5 rounded-lg bg-white dark:bg-obsidian-900 border border-indigo-200/70 dark:border-indigo-800/60 font-mono text-[11px] break-all select-all text-slate-900 dark:text-white">
            {createdInvite.activation_url}
          </div>
          {createdInvite.email_delivery && !createdInvite.email_delivery.sent && (
            <p className="text-[11px] font-mono text-amber-700 dark:text-amber-300">
              {createdInvite.email_delivery.detail} Share this single-use link securely with the user to complete password setup.
            </p>
          )}
        </div>
      )}

      {/* Filter Bar */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap rounded-lg border border-slate-200/80 dark:border-white/[0.08] p-0.5 bg-slate-50 dark:bg-obsidian-900 text-xs">
          {[
            { id: 'all', label: `All (${users.length})` },
            { id: 'manager', label: `Managers (${users.filter((u) => u.role === 'manager').length})` },
            { id: 'staff', label: `Staff (${users.filter((u) => u.role === 'staff').length})` },
            { id: 'pending', label: `Pending Activation (${users.filter((u) => u.requires_password_setup).length})` },
            { id: 'inactive', label: `Deactivated (${users.filter((u) => !u.is_active && !u.requires_password_setup).length})` },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setRoleFilter(tab.id)}
              className={`px-3 py-1 rounded-md font-medium transition ${
                roleFilter === tab.id
                  ? 'bg-white dark:bg-obsidian-800 text-slate-900 dark:text-white shadow-2xs ring-1 ring-slate-200/80 dark:ring-white/[0.08]'
                  : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={storeFilter}
            onChange={(e) => setStoreFilter(e.target.value)}
            aria-label="Filter by store"
            className="px-3 py-1.5 rounded-lg text-xs bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
          >
            <option value="">All Registered Stores</option>
            {stores.map((s) => (
              <option key={s.id} value={String(s.id)}>
                {s.name} ({s.code})
              </option>
            ))}
          </select>

          <div className="relative w-full sm:w-64">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, username, email..."
              className="w-full pl-9 pr-3 py-1.5 rounded-lg text-xs bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
            />
          </div>
        </div>
      </div>

      {/* Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Name</th>
                <th className="px-5 py-3">Email</th>
                <th className="px-5 py-3">Assigned Store</th>
                <th className="px-5 py-3">Role</th>
                <th className="px-5 py-3">Account Status</th>
                <th className="px-5 py-3">Created Date</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={7} className="p-8 text-center text-slate-400">Loading platform accounts...</td></tr>
              ) : filteredUsers.length === 0 ? (
                <tr><td colSpan={7} className="p-8 text-center text-slate-400">No accounts match filter.</td></tr>
              ) : (
                filteredUsers.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-900 dark:text-white">{u.full_name}</div>
                      <div className="text-[10px] font-mono text-slate-400">@{u.username}</div>
                    </td>
                    <td className="px-5 py-3.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                      {u.email}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-[11px] text-slate-700 dark:text-slate-300">
                      {u.stores?.length > 0
                        ? u.stores.map((s) => `${s.name} (${s.code})`).join(', ')
                        : 'Unassigned'}
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge variant={u.role === 'manager' ? 'primary' : 'info'} size="sm">
                        {String(u.role).toUpperCase()}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5">
                      {u.requires_password_setup ? (
                        <Badge variant="warning" size="sm">PENDING ACTIVATION</Badge>
                      ) : u.is_active ? (
                        <Badge variant="success" size="sm">ACTIVE</Badge>
                      ) : (
                        <Badge variant="danger" size="sm">DEACTIVATED</Badge>
                      )}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-[11px] text-slate-500">
                      {new Date(u.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Button variant="ghost" size="sm" onClick={() => handleViewUser(u.id)} icon={Eye}>
                          View
                        </Button>
                        <Button variant="secondary" size="sm" onClick={() => openEditModal(u)} icon={Edit2}>
                          Edit
                        </Button>
                        {!u.requires_password_setup && (
                          <Button
                            variant={u.is_active ? 'outline' : 'primary'}
                            size="sm"
                            onClick={() => handleToggleStatus(u)}
                          >
                            {u.is_active ? 'Deactivate' : 'Activate'}
                          </Button>
                        )}
                        <Button variant="danger" size="sm" onClick={() => handleDeleteUser(u)} icon={Trash2}>
                          Delete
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

      {/* Create Manager or Staff Modal */}
      <Modal
        isOpen={isCreateOpen}
        onClose={() => setIsCreateOpen(false)}
        title="Create Store Manager or Staff Account"
      >
        <form onSubmit={handleCreateUser} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Full Name *</label>
            <input
              type="text"
              required
              value={createForm.full_name}
              onChange={(e) => setCreateForm({ ...createForm, full_name: e.target.value })}
              placeholder="e.g. Jordan Taylor"
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Username *</label>
              <input
                type="text"
                required
                minLength={3}
                value={createForm.username}
                onChange={(e) => setCreateForm({ ...createForm, username: e.target.value })}
                placeholder="jordan_mgr"
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Role *</label>
              <select
                value={createForm.role}
                onChange={(e) => setCreateForm({ ...createForm, role: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
              >
                <option value="manager">MANAGER</option>
                <option value="staff">STAFF</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Email *</label>
            <input
              type="email"
              required
              value={createForm.email}
              onChange={(e) => setCreateForm({ ...createForm, email: e.target.value })}
              placeholder="jordan@retailstore.com"
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Assign to Store *</label>
            <select
              required
              value={createForm.store_id}
              onChange={(e) => setCreateForm({ ...createForm, store_id: e.target.value })}
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
            >
              <option value="" disabled>Select an active store...</option>
              {activeStores.map((s) => (
                <option key={s.id} value={String(s.id)}>
                  {s.name} ({s.code})
                </option>
              ))}
            </select>
          </div>

          <p className="text-[11px] font-mono text-slate-400">
            Account activation uses a single-use hashed invitation link so the user sets their own password securely.
          </p>

          <div className="pt-2 flex justify-end gap-2">
            <Button variant="ghost" type="button" onClick={() => setIsCreateOpen(false)}>Cancel</Button>
            <Button variant="primary" type="submit">Create &amp; Generate Activation Link</Button>
          </div>
        </form>
      </Modal>

      {/* View Account Details Modal */}
      <Modal
        isOpen={Boolean(viewingUser)}
        onClose={() => setViewingUser(null)}
        title="Platform Account Details"
      >
        {viewingUser && (
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Full Name</span>
              <span className="font-semibold text-slate-900 dark:text-white">{viewingUser.full_name}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Username</span>
              <span className="font-mono">@{viewingUser.username}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Email</span>
              <span className="font-mono">{viewingUser.email}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Role</span>
              <Badge variant={viewingUser.role === 'manager' ? 'primary' : 'info'} size="sm">
                {String(viewingUser.role).toUpperCase()}
              </Badge>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Assigned Store</span>
              <span className="font-mono">
                {viewingUser.stores?.length > 0
                  ? viewingUser.stores.map((s) => `${s.name} (${s.code})`).join(', ')
                  : 'Unassigned'}
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Status</span>
              <span className="font-mono">
                {viewingUser.requires_password_setup
                  ? 'PENDING ACTIVATION'
                  : viewingUser.is_active
                  ? 'ACTIVE'
                  : 'DEACTIVATED'}
              </span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">Created / Last Sign-In</span>
              <span className="font-mono">
                {new Date(viewingUser.created_at).toLocaleDateString()} •{' '}
                {viewingUser.last_login ? new Date(viewingUser.last_login).toLocaleString() : 'Never'}
              </span>
            </div>
            <div className="pt-2 flex justify-end">
              <Button variant="secondary" onClick={() => setViewingUser(null)}>Close</Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Edit Account Modal (Profile, Role MANAGER<->STAFF, Store Reassignment, Status) */}
      <Modal
        isOpen={Boolean(editingUser)}
        onClose={() => setEditingUser(null)}
        title={`Edit Account: ${editingUser?.full_name || ''}`}
      >
        {editingUser && (
          <form onSubmit={handleEditUser} className="space-y-4">
            {editError && (
              <div className="p-2.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 text-xs text-rose-700 dark:text-rose-300">
                {editError}
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={editForm.full_name}
                onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Username *</label>
                <input
                  type="text"
                  required
                  minLength={3}
                  value={editForm.username}
                  onChange={(e) => setEditForm({ ...editForm, username: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Role *</label>
                <select
                  value={editForm.role}
                  onChange={(e) => setEditForm({ ...editForm, role: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
                >
                  <option value="manager">MANAGER</option>
                  <option value="staff">STAFF</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Email *</label>
              <input
                type="email"
                required
                value={editForm.email}
                onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Assigned Store *</label>
              <select
                required
                value={editForm.store_id}
                onChange={(e) => setEditForm({ ...editForm, store_id: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
              >
                <option value="" disabled>Select an active store...</option>
                {activeStores.map((s) => (
                  <option key={s.id} value={String(s.id)}>
                    {s.name} ({s.code})
                  </option>
                ))}
              </select>
            </div>

            {!editingUser.requires_password_setup && (
              <label className="flex items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
                <input
                  type="checkbox"
                  checked={editForm.is_active}
                  onChange={(e) => setEditForm({ ...editForm, is_active: e.target.checked })}
                />
                <span>Account Active (can sign in to assigned store portal)</span>
              </label>
            )}

            <div className="pt-2 flex justify-end gap-2">
              <Button variant="ghost" type="button" onClick={() => setEditingUser(null)}>Cancel</Button>
              <Button variant="primary" type="submit">Save Changes</Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
