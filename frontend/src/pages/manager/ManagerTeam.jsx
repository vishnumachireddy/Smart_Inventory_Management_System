import React, { useState, useEffect } from 'react';
import {
  Plus,
  UserCheck,
  UserX,
  AlertCircle,
  Check,
  Copy,
  Mail,
  Clock,
  Eye,
  Edit2,
  Trash2,
  Shield,
  Search,
  Users as UsersIcon,
} from 'lucide-react';
import api from '../../services/api';
import { Button, Badge, Card } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';
import { useAuth } from '../../context/AuthContext';

export const ManagerTeam = () => {
  const { currentStore } = useAuth();
  const [teamStore, setTeamStore] = useState(null);
  const [staffList, setStaffList] = useState([]);
  const [otherManagers, setOtherManagers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');

  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [createdInvite, setCreatedInvite] = useState(null);
  const [copiedUrl, setCopiedUrl] = useState(false);

  // Add Staff Modal
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [addForm, setAddForm] = useState({
    full_name: '',
    username: '',
    email: '',
  });

  // View Staff Modal
  const [viewingStaff, setViewingStaff] = useState(null);

  // Edit Staff Modal
  const [editingStaff, setEditingStaff] = useState(null);
  const [editForm, setEditForm] = useState({
    full_name: '',
    username: '',
    email: '',
  });

  // Lifecycle Deactivate / Reactivate Modals
  const [deactivatingStaff, setDeactivatingStaff] = useState(null);
  const [deactivateReason, setDeactivateReason] = useState('');
  const [reactivatingStaff, setReactivatingStaff] = useState(null);
  const [reactivateRequireReset, setReactivateRequireReset] = useState(false);
  const [reactivateNotes, setReactivateNotes] = useState('');
  const [lifecycleBusy, setLifecycleBusy] = useState(false);

  const loadTeam = async () => {
    setLoading(true);
    try {
      const res = await api.get('/users');
      setTeamStore(res.data?.store || currentStore);
      setStaffList(res.data?.staff || []);
      setOtherManagers(res.data?.other_managers || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load store team directory.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTeam();
  }, [currentStore?.id]);

  const handleAddStaff = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const res = await api.post('/users', {
        full_name: addForm.full_name,
        username: addForm.username,
        email: addForm.email,
        role: 'staff',
        send_invite: true,
      });
      setIsAddOpen(false);
      setAddForm({ full_name: '', username: '', email: '' });
      setCreatedInvite(res.data);
      setSuccessMsg(`Invitation generated for Staff member ${res.data.full_name} (${res.data.email}).`);
      loadTeam();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to invite staff member.');
    }
  };

  const handleViewStaff = async (staffId) => {
    setErrorMsg('');
    try {
      const res = await api.get(`/users/${staffId}`);
      setViewingStaff(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to inspect staff details.');
    }
  };

  const openEditModal = (member) => {
    setErrorMsg('');
    setEditingStaff(member);
    setEditForm({
      full_name: member.full_name || '',
      username: member.username || '',
      email: member.email || '',
    });
  };

  const handleEditStaff = async (e) => {
    e.preventDefault();
    if (!editingStaff) return;
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.put(`/users/${editingStaff.id}`, {
        full_name: editForm.full_name,
        username: editForm.username,
        email: editForm.email,
      });
      setEditingStaff(null);
      setSuccessMsg(`Updated details for Staff member '${editForm.full_name}'.`);
      setTimeout(() => setSuccessMsg(''), 4000);
      loadTeam();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update staff account.');
    }
  };

  const handleToggleStatus = (member) => {
    setErrorMsg('');
    if (member.is_active) {
      setDeactivateReason('');
      setDeactivatingStaff(member);
    } else {
      setReactivateRequireReset(false);
      setReactivateNotes('');
      setReactivatingStaff(member);
    }
  };

  const confirmDeactivate = async (e) => {
    e.preventDefault();
    if (!deactivatingStaff) return;
    setLifecycleBusy(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const res = await api.post(`/users/${deactivatingStaff.id}/deactivate`, {
        reason: deactivateReason.trim() || null,
      });
      setSuccessMsg(res.data?.message || `Staff account '${deactivatingStaff.username}' deactivated and sessions revoked.`);
      setDeactivatingStaff(null);
      loadTeam();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to deactivate staff account.');
    } finally {
      setLifecycleBusy(false);
    }
  };

  const confirmReactivate = async (e) => {
    e.preventDefault();
    if (!reactivatingStaff) return;
    setLifecycleBusy(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const res = await api.post(`/users/${reactivatingStaff.id}/reactivate`, {
        require_password_reset: reactivateRequireReset,
        notes: reactivateNotes.trim() || null,
      });
      setSuccessMsg(res.data?.message || `Staff account '${reactivatingStaff.username}' reactivated.`);
      setReactivatingStaff(null);
      loadTeam();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to reactivate staff account.');
    } finally {
      setLifecycleBusy(false);
    }
  };

  const handleDeleteStaff = async (member) => {
    if (
      !window.confirm(
        `Delete Staff account '${member.full_name}' (@${member.username})?\n\nIf this member has recorded POS sales or stock movements, their account will be deactivated and archived to preserve audit history; otherwise it will be removed cleanly.`
      )
    ) {
      return;
    }
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const res = await api.delete(`/users/${member.id}`);
      setSuccessMsg(res.data?.message || `Processed removal for '${member.username}'.`);
      setTimeout(() => setSuccessMsg(''), 5000);
      loadTeam();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to delete staff account.');
    }
  };

  const copyInviteUrl = () => {
    if (!createdInvite?.activation_url) return;
    navigator.clipboard.writeText(createdInvite.activation_url);
    setCopiedUrl(true);
    setTimeout(() => setCopiedUrl(false), 3000);
  };

  const filteredStaff = staffList.filter((u) => {
    const term = searchQuery.trim().toLowerCase();
    const matchesSearch =
      !term ||
      (u.full_name || '').toLowerCase().includes(term) ||
      (u.email || '').toLowerCase().includes(term) ||
      (u.username || '').toLowerCase().includes(term) ||
      (u.employee_code || '').toLowerCase().includes(term) ||
      (u.phone || '').toLowerCase().includes(term);
    if (!matchesSearch) return false;
    if (statusFilter === 'active') return u.is_active && !u.requires_password_setup;
    if (statusFilter === 'pending') return u.requires_password_setup;
    if (statusFilter === 'inactive') return !u.is_active && !u.requires_password_setup;
    return true;
  });

  const activeStoreLabel = teamStore || currentStore;

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              Team Management
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 font-bold uppercase">
              {activeStoreLabel?.code || 'STORE SCOPE'}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Manage Staff accounts in {activeStoreLabel?.name || 'your store'}. New Staff receive single-use activation links to set their own password.
          </p>
        </div>
        <Button
          onClick={() => {
            setErrorMsg('');
            setIsAddOpen(true);
          }}
          icon={Plus}
        >
          Add Staff
        </Button>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2.5 text-xs text-rose-700 dark:text-rose-300 font-medium">
          <AlertCircle className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400" />
          <span>{errorMsg}</span>
        </div>
      )}

      {successMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 flex items-center gap-2.5 text-xs text-emerald-700 dark:text-emerald-300 font-medium">
          <Check className="w-4 h-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
          <span>{successMsg}</span>
        </div>
      )}

      {createdInvite?.activation_url && (
        <div className="p-4 rounded-xl bg-blue-50 dark:bg-blue-950/30 border border-blue-200 dark:border-blue-800/50 space-y-2 text-xs">
          <div className="flex items-center justify-between">
            <span className="font-semibold text-blue-900 dark:text-blue-200 flex items-center gap-1.5">
              <Mail className="w-4 h-4 text-blue-500" />
              Single-Use Staff Activation Link for {createdInvite.full_name}
            </span>
            <button
              type="button"
              onClick={copyInviteUrl}
              className="flex items-center gap-1 font-mono text-blue-600 dark:text-blue-400 font-semibold hover:underline"
            >
              {copiedUrl ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
              <span>{copiedUrl ? 'Copied' : 'Copy Link'}</span>
            </button>
          </div>
          <div className="p-2.5 rounded-lg bg-white dark:bg-obsidian-900 border border-blue-200/70 dark:border-blue-800/60 font-mono text-[11px] break-all select-all text-slate-900 dark:text-white">
            {createdInvite.activation_url}
          </div>
          {createdInvite.email_delivery && !createdInvite.email_delivery.sent && (
            <p className="text-[11px] font-mono text-amber-700 dark:text-amber-300">
              {createdInvite.email_delivery.detail} Share this time-limited link securely with the Staff member.
            </p>
          )}
        </div>
      )}

      {/* ================================================================= */}
      {/* SECTION A: STAFF MANAGEMENT                                       */}
      {/* ================================================================= */}
      <div className="space-y-3">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <UsersIcon className="w-4 h-4 text-emerald-500" />
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Staff Management
            </h2>
            <Badge variant="info" size="sm">{staffList.length} Staff</Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search staff name, email, ID..."
                className="pl-8 pr-3 py-1.5 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex flex-wrap rounded-lg border border-slate-200/80 dark:border-white/[0.08] p-0.5 bg-slate-50 dark:bg-obsidian-900 text-xs">
            {[
              { id: 'all', label: `All (${staffList.length})` },
              { id: 'active', label: `Active (${staffList.filter((u) => u.is_active && !u.requires_password_setup).length})` },
              { id: 'pending', label: `Pending (${staffList.filter((u) => u.requires_password_setup).length})` },
              { id: 'inactive', label: `Deactivated (${staffList.filter((u) => !u.is_active && !u.requires_password_setup).length})` },
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setStatusFilter(tab.id)}
                className={`px-3 py-1 rounded-md font-medium transition ${
                  statusFilter === tab.id
                    ? 'bg-white dark:bg-obsidian-800 text-slate-900 dark:text-white shadow-2xs ring-1 ring-slate-200/80 dark:ring-white/[0.08]'
                    : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
            </div>
          </div>
        </div>

        <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
                <tr>
                  <th className="px-5 py-3">Name</th>
                  <th className="px-5 py-3">Email</th>
                  <th className="px-5 py-3">Account Status</th>
                  <th className="px-5 py-3">Created Date</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
                {loading ? (
                  <tr>
                    <td colSpan={5} className="p-8 text-center text-xs text-slate-400">
                      Loading staff directory...
                    </td>
                  </tr>
                ) : filteredStaff.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="p-8 text-center text-xs text-slate-400">
                      No staff members match the current filter.
                    </td>
                  </tr>
                ) : (
                  filteredStaff.map((member) => (
                    <tr
                      key={member.id}
                      className={`hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition ${
                        !member.is_active && !member.requires_password_setup ? 'opacity-65 bg-slate-50/40 dark:bg-obsidian-950/40' : ''
                      }`}
                    >
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{member.full_name}</div>
                        <div className="text-[10px] font-mono text-slate-400">@{member.username}</div>
                      </td>
                      <td className="px-5 py-3.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                        {member.email}
                      </td>
                      <td className="px-5 py-3.5">
                        {member.requires_password_setup ? (
                          <span className="text-amber-600 dark:text-amber-400 font-mono text-[11px] font-medium inline-flex items-center gap-1">
                            <Clock className="w-3.5 h-3.5" /> Pending Activation
                          </span>
                        ) : member.is_active ? (
                          <span className="text-emerald-600 dark:text-emerald-400 font-mono text-[11px] font-medium inline-flex items-center gap-1">
                            <UserCheck className="w-3.5 h-3.5" /> Active
                          </span>
                        ) : (
                          <span className="text-rose-500 font-mono text-[11px] font-medium inline-flex items-center gap-1">
                            <UserX className="w-3.5 h-3.5" /> Deactivated
                          </span>
                        )}
                      </td>
                      <td className="px-5 py-3.5 text-slate-500 font-mono text-[11px]">
                        {new Date(member.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleViewStaff(member.id)}
                            icon={Eye}
                          >
                            View
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => openEditModal(member)}
                            icon={Edit2}
                          >
                            Edit
                          </Button>
                          {!member.requires_password_setup && (
                            <Button
                              variant={member.is_active ? 'outline' : 'primary'}
                              size="sm"
                              onClick={() => handleToggleStatus(member)}
                            >
                              {member.is_active ? 'Deactivate' : 'Activate'}
                            </Button>
                          )}
                          <Button
                            variant="danger"
                            size="sm"
                            onClick={() => handleDeleteStaff(member)}
                            icon={Trash2}
                          >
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
      </div>

      {/* ================================================================= */}
      {/* SECTION B: OTHER MANAGERS (READ-ONLY BASIC IDENTITY ONLY)         */}
      {/* ================================================================= */}
      <Card
        title="Other Managers"
        subtitle={`Read-only colleague list for ${activeStoreLabel?.name || 'this store'} — Manager roles & accounts are governed by Platform Admin`}
      >
        {loading ? (
          <div className="py-6 text-center text-xs text-slate-400">Loading store managers...</div>
        ) : otherManagers.length === 0 ? (
          <div className="py-6 text-center text-xs text-slate-400">
            No other Managers are currently assigned to this store.
          </div>
        ) : (
          <div className="overflow-x-auto -mx-5 -my-4">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
                <tr>
                  <th className="px-5 py-3">Manager Name</th>
                  <th className="px-5 py-3">Email</th>
                  <th className="px-5 py-3 text-right">Access Scope</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
                {otherManagers.map((mgr) => (
                  <tr key={mgr.id}>
                    <td className="px-5 py-3 font-semibold text-slate-900 dark:text-white">
                      <div className="flex items-center gap-2">
                        <Shield className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                        <span>{mgr.full_name}</span>
                      </div>
                    </td>
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                      {mgr.email}
                    </td>
                    <td className="px-5 py-3 text-right">
                      <Badge variant="default" size="sm">Read-only</Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Add Staff Modal (NO Role Selector — Always STAFF) */}
      <Modal
        isOpen={isAddOpen}
        onClose={() => setIsAddOpen(false)}
        title={`Invite Staff Member to ${activeStoreLabel?.name || 'Store'}`}
      >
        <form onSubmit={handleAddStaff} className="space-y-4">
          <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.08] text-[11px] text-slate-600 dark:text-slate-300">
            Assigned Store: <strong>{activeStoreLabel?.name}</strong> (<span className="font-mono">{activeStoreLabel?.code}</span>) • Role: <strong className="font-mono">STAFF</strong>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Full Name *</label>
            <input
              type="text"
              required
              value={addForm.full_name}
              onChange={(e) => setAddForm({ ...addForm, full_name: e.target.value })}
              placeholder="e.g. Jordan Patel"
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Username *</label>
            <input
              type="text"
              required
              minLength={3}
              value={addForm.username}
              onChange={(e) => setAddForm({ ...addForm, username: e.target.value })}
              placeholder="e.g. jordan_pos"
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Work Email *</label>
            <input
              type="email"
              required
              value={addForm.email}
              onChange={(e) => setAddForm({ ...addForm, email: e.target.value })}
              placeholder="jordan@store.com"
              className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
          </div>

          <p className="text-[11px] font-mono text-slate-400">
            No plaintext password is created or emailed. A single-use activation token will be generated for the Staff member to set their password.
          </p>

          <div className="pt-2 flex items-center justify-end gap-2">
            <Button variant="ghost" type="button" onClick={() => setIsAddOpen(false)}>Cancel</Button>
            <Button variant="primary" type="submit">Send Staff Invitation</Button>
          </div>
        </form>
      </Modal>

      {/* View Staff Modal */}
      <Modal
        isOpen={Boolean(viewingStaff)}
        onClose={() => setViewingStaff(null)}
        title="Staff Account Details"
      >
        {viewingStaff && (
          <div className="space-y-3 text-xs">
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Full Name</span>
              <span className="font-semibold text-slate-900 dark:text-white">{viewingStaff.full_name}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Username</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">@{viewingStaff.username}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Email</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{viewingStaff.email}</span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Assigned Role</span>
              <Badge variant="info" size="sm">{String(viewingStaff.role).toUpperCase()}</Badge>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Status</span>
              <span className="font-mono">
                {viewingStaff.requires_password_setup
                  ? 'Pending Activation'
                  : viewingStaff.is_active
                  ? 'Active'
                  : 'Deactivated'}
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Created Date</span>
              <span className="font-mono">{new Date(viewingStaff.created_at).toLocaleString()}</span>
            </div>
            <div className="flex justify-between py-1.5">
              <span className="text-slate-500">Last Sign-In</span>
              <span className="font-mono">
                {viewingStaff.last_login ? new Date(viewingStaff.last_login).toLocaleString() : 'Never'}
              </span>
            </div>
            <div className="flex justify-between py-1.5 border-b border-slate-100 dark:border-white/[0.06]">
              <span className="text-slate-500">Phone / Employee ID</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">
                {viewingStaff.phone || '—'} • {viewingStaff.employee_code || '—'}
              </span>
            </div>
            {viewingStaff.deactivated_at && (
              <div className="p-2.5 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200/70 text-rose-800 dark:text-rose-200">
                Deactivated on {new Date(viewingStaff.deactivated_at).toLocaleString()}
                {viewingStaff.deactivation_reason ? ` — ${viewingStaff.deactivation_reason}` : ''}
              </div>
            )}
            {viewingStaff.activity_summary && (
              <div className="grid grid-cols-2 gap-2 py-2">
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06]">
                  <div className="text-[10px] font-mono text-slate-400">POS SALES</div>
                  <div className="text-base font-bold font-mono text-slate-900 dark:text-white">
                    {viewingStaff.activity_summary.sales_processed}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06]">
                  <div className="text-[10px] font-mono text-slate-400">STOCK MOVEMENTS</div>
                  <div className="text-base font-bold font-mono text-slate-900 dark:text-white">
                    {viewingStaff.activity_summary.stock_movements_logged}
                  </div>
                </div>
              </div>
            )}
            {viewingStaff.recent_audit_logs?.length > 0 && (
              <div className="space-y-1 max-h-32 overflow-y-auto pt-1">
                <div className="text-[10px] font-mono uppercase text-slate-400">Recent Audit Activity</div>
                {viewingStaff.recent_audit_logs.map((l) => (
                  <div key={l.id} className="flex justify-between text-[11px] py-1 border-b border-slate-100 dark:border-white/[0.04]">
                    <span className="font-mono text-slate-700 dark:text-slate-300">{l.action}</span>
                    <span className="font-mono text-slate-400">{new Date(l.created_at).toLocaleDateString()}</span>
                  </div>
                ))}
              </div>
            )}
            <div className="pt-2 flex justify-end">
              <Button variant="secondary" onClick={() => setViewingStaff(null)}>Close</Button>
            </div>
          </div>
        )}
      </Modal>

      {/* Deactivate Staff Modal */}
      <Modal
        isOpen={Boolean(deactivatingStaff)}
        onClose={() => setDeactivatingStaff(null)}
        title="Deactivate Staff Member"
      >
        {deactivatingStaff && (
          <form onSubmit={confirmDeactivate} className="space-y-4 text-xs">
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/60 text-rose-800 dark:text-rose-200">
              Deactivating <strong>{deactivatingStaff.full_name}</strong> immediately revokes active sessions and refresh tokens. Historical sales, inventory movements, and audit logs remain preserved.
            </div>
            <div>
              <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
                Reason <span className="text-slate-400 font-normal">(optional)</span>
              </label>
              <input
                type="text"
                value={deactivateReason}
                onChange={(e) => setDeactivateReason(e.target.value)}
                placeholder="e.g. Employee resigned, end of seasonal contract..."
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08]"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setDeactivatingStaff(null)}>Cancel</Button>
              <Button type="submit" variant="danger" loading={lifecycleBusy}>Confirm Deactivation</Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Reactivate Staff Modal */}
      <Modal
        isOpen={Boolean(reactivatingStaff)}
        onClose={() => setReactivatingStaff(null)}
        title="Reactivate Staff Member"
      >
        {reactivatingStaff && (
          <form onSubmit={confirmReactivate} className="space-y-4 text-xs">
            <p className="text-slate-600 dark:text-slate-300">
              Reactivating <strong>{reactivatingStaff.full_name}</strong> restores their access at <strong>{activeStoreLabel?.name}</strong> and records an audit event.
            </p>
            <label className="flex items-center gap-2 cursor-pointer p-2.5 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70">
              <input
                type="checkbox"
                checked={reactivateRequireReset}
                onChange={(e) => setReactivateRequireReset(e.target.checked)}
              />
              <span>Require password setup / fresh single-use activation email before sign-in</span>
            </label>
            <div>
              <label className="block font-medium text-slate-700 dark:text-slate-300 mb-1">
                Notes <span className="text-slate-400 font-normal">(optional)</span>
              </label>
              <input
                type="text"
                value={reactivateNotes}
                onChange={(e) => setReactivateNotes(e.target.value)}
                placeholder="e.g. Returned from leave / rehired..."
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08]"
              />
            </div>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setReactivatingStaff(null)}>Cancel</Button>
              <Button type="submit" variant="primary" loading={lifecycleBusy}>Confirm Reactivation</Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Edit Staff Modal (NO Role or Store Selector) */}
      <Modal
        isOpen={Boolean(editingStaff)}
        onClose={() => setEditingStaff(null)}
        title="Edit Staff Account"
      >
        {editingStaff && (
          <form onSubmit={handleEditStaff} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Full Name *</label>
              <input
                type="text"
                required
                value={editForm.full_name}
                onChange={(e) => setEditForm({ ...editForm, full_name: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Username *</label>
              <input
                type="text"
                required
                minLength={3}
                value={editForm.username}
                onChange={(e) => setEditForm({ ...editForm, username: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Email *</label>
              <input
                type="email"
                required
                value={editForm.email}
                onChange={(e) => setEditForm({ ...editForm, email: e.target.value })}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div className="pt-2 flex justify-end gap-2">
              <Button variant="ghost" type="button" onClick={() => setEditingStaff(null)}>Cancel</Button>
              <Button variant="primary" type="submit">Save Changes</Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
