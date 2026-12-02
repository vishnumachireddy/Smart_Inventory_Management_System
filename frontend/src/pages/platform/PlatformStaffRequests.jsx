import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Copy,
  Eye,
  Mail,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  Trash2,
  UserCheck,
  XCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';

const STATUS_BADGES = {
  PENDING_EMAIL_VERIFICATION: { variant: 'warning', label: 'Pending Email' },
  PENDING_MANAGER_VERIFICATION: { variant: 'info', label: 'Pending Manager' },
  PENDING_ADMIN_APPROVAL: { variant: 'purple', label: 'Pending Approval' },
  APPROVED: { variant: 'success', label: 'Approved' },
  REJECTED: { variant: 'danger', label: 'Rejected' },
  EXPIRED: { variant: 'neutral', label: 'Expired' },
};

export const PlatformStaffRequests = () => {
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);

  const [statusFilter, setStatusFilter] = useState('');
  const [storeFilter, setStoreFilter] = useState('');
  const [search, setSearch] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [selectedIds, setSelectedIds] = useState([]);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [manualFallbackUrl, setManualFallbackUrl] = useState('');

  // Detail modal
  const [detail, setDetail] = useState(null);
  const [approveStoreId, setApproveStoreId] = useState('');
  const [approveNotes, setApproveNotes] = useState('');
  const [overrideManager, setOverrideManager] = useState(false);
  const [rejectReason, setRejectReason] = useState('');
  const [busyAction, setBusyAction] = useState(false);

  // Bulk modal
  const [bulkModal, setBulkModal] = useState(null); // { action: 'REJECT' | 'EXPIRE' }
  const [bulkReason, setBulkReason] = useState('');
  const [bulkConfirm, setBulkConfirm] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = { sort, page, page_size: pageSize };
      if (statusFilter) params.status = statusFilter;
      if (storeFilter) params.store_id = storeFilter;
      if (search.trim()) params.search = search.trim();
      if (dateFrom) params.date_from = dateFrom;
      if (dateTo) params.date_to = dateTo;

      const [sumRes, listRes, storeRes] = await Promise.all([
        api.get('/platform/staff-requests/summary'),
        api.get('/platform/staff-requests', { params }),
        api.get('/platform/stores'),
      ]);
      setSummary(sumRes.data);
      setItems(listRes.data?.items || []);
      setTotal(listRes.data?.total || 0);
      setStores(storeRes.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load staff registration queue.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [statusFilter, storeFilter, sort, page, dateFrom, dateTo]);

  const openDetail = async (id) => {
    setErrorMsg('');
    setManualFallbackUrl('');
    try {
      const res = await api.get(`/platform/staff-requests/${id}`);
      const d = res.data;
      setDetail(d);
      setApproveStoreId(String(d.final_store_id || d.requested_store_id));
      setApproveNotes(d.admin_notes || '');
      setOverrideManager(!d.store_has_active_manager && d.status === 'PENDING_MANAGER_VERIFICATION');
      setRejectReason('');
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load application details.');
    }
  };

  const handleApprove = async () => {
    if (!detail) return;
    setBusyAction(true);
    setErrorMsg('');
    setSuccessMsg('');
    setManualFallbackUrl('');
    try {
      const res = await api.post(`/platform/staff-requests/${detail.id}/approve`, {
        final_store_id: Number(approveStoreId) || detail.requested_store_id,
        admin_notes: approveNotes.trim() || null,
        override_manager: overrideManager,
      });
      const emailSent = res.data?.email_delivery?.sent;
      setSuccessMsg(
        emailSent
          ? `Approved ${detail.full_name} (@${res.data.username}) and delivered activation link via email.`
          : `Approved ${detail.full_name} (@${res.data.username}). SMTP did not deliver — manual activation fallback provided below.`
      );
      if (res.data?.manual_activation_url) {
        setManualFallbackUrl(res.data.manual_activation_url);
      }
      await openDetail(detail.id);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Approval failed.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleReject = async () => {
    if (!detail || rejectReason.trim().length < 3) {
      setErrorMsg('Provide a rejection reason (at least 3 characters).');
      return;
    }
    setBusyAction(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.post(`/platform/staff-requests/${detail.id}/reject`, {
        reason: rejectReason.trim(),
        admin_notes: approveNotes.trim() || null,
      });
      setSuccessMsg(`Application ${detail.reference_code} rejected.`);
      await openDetail(detail.id);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Rejection failed.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleResendInvitation = async () => {
    if (!detail) return;
    setBusyAction(true);
    setErrorMsg('');
    setManualFallbackUrl('');
    try {
      const res = await api.post(`/platform/staff-requests/${detail.id}/resend-invitation`);
      const emailSent = res.data?.email_delivery?.sent;
      setSuccessMsg(
        emailSent
          ? 'Fresh invitation generated (previous links invalidated) and delivered via Brevo SMTP.'
          : 'Fresh invitation generated (previous links invalidated). SMTP unavailable — copy manual activation link below.'
      );
      if (res.data?.manual_activation_url) {
        setManualFallbackUrl(res.data.manual_activation_url);
      }
      await openDetail(detail.id);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to resend invitation.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleResendVerification = async () => {
    if (!detail) return;
    setBusyAction(true);
    setErrorMsg('');
    try {
      const res = await api.post(`/platform/staff-requests/${detail.id}/resend-verification`);
      setSuccessMsg(res.data?.message || 'Verification email resent.');
      await openDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to resend verification email.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleAnonymize = async () => {
    if (!detail || !window.confirm('Permanently redact applicant PII for retention compliance?')) return;
    setBusyAction(true);
    try {
      const res = await api.post(`/platform/staff-requests/${detail.id}/anonymize`);
      setSuccessMsg(res.data?.message || 'Application PII anonymized.');
      await openDetail(detail.id);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Anonymization failed.');
    } finally {
      setBusyAction(false);
    }
  };

  const handleBulkSubmit = async (e) => {
    e.preventDefault();
    if (!bulkModal || !bulkConfirm) return;
    setBusyAction(true);
    setErrorMsg('');
    try {
      const res = await api.post('/platform/staff-requests/bulk', {
        request_ids: selectedIds,
        action: bulkModal.action,
        reason: bulkReason.trim() || null,
        confirm: true,
      });
      setSuccessMsg(`Bulk ${bulkModal.action}: updated ${res.data.updated} request(s), skipped ${res.data.skipped?.length || 0}.`);
      setBulkModal(null);
      setBulkReason('');
      setBulkConfirm(false);
      setSelectedIds([]);
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Bulk operation failed.');
    } finally {
      setBusyAction(false);
    }
  };

  const toggleSelect = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Staff Registration Governance
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Review verified staff registrations, verify email delivery logs, issue activation invitations, and oversee store transfers.
          </p>
        </div>
        <Button variant="secondary" size="sm" icon={RefreshCw} onClick={loadData}>
          Refresh
        </Button>
      </div>

      {/* Overview KPI Cards */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
          {[
            { label: 'Total', value: summary.total, filter: '' },
            { label: 'Pending Email', value: summary.pending_email_verification, filter: 'PENDING_EMAIL_VERIFICATION' },
            { label: 'Pending Manager', value: summary.pending_manager_verification, filter: 'PENDING_MANAGER_VERIFICATION' },
            { label: 'Pending Admin', value: summary.pending_admin_approval, filter: 'PENDING_ADMIN_APPROVAL' },
            { label: 'Approved', value: summary.approved, filter: 'APPROVED' },
            { label: 'Rejected', value: summary.rejected, filter: 'REJECTED' },
            { label: 'Expired', value: summary.expired, filter: 'EXPIRED' },
          ].map((card) => (
            <button
              key={card.label}
              type="button"
              onClick={() => {
                setStatusFilter(card.filter);
                setPage(1);
              }}
              className={`p-3.5 rounded-xl border text-left transition ${
                statusFilter === card.filter
                  ? 'bg-indigo-50/80 dark:bg-indigo-950/30 border-indigo-400 dark:border-indigo-500/40'
                  : 'bg-white dark:bg-obsidian-900 border-slate-200/80 dark:border-white/[0.08] hover:border-slate-300'
              }`}
            >
              <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">{card.label}</div>
              <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-1">{card.value}</div>
            </button>
          ))}
        </div>
      )}

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {successMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-300">
          <Check className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Search & Filter Bar */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            setPage(1);
            loadData();
          }}
          className="lg:col-span-2 flex gap-2"
        >
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Name, email, phone, employee ID..."
              className="w-full pl-8 pr-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
            />
          </div>
          <Button type="submit" variant="secondary" size="sm">Search</Button>
        </form>

        <select
          aria-label="Filter by store"
          value={storeFilter}
          onChange={(e) => {
            setStoreFilter(e.target.value);
            setPage(1);
          }}
          className="px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
        >
          <option value="">All Stores</option>
          {stores.map((s) => (
            <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
          ))}
        </select>

        <select
          aria-label="Sort order"
          value={sort}
          onChange={(e) => {
            setSort(e.target.value);
            setPage(1);
          }}
          className="px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
        >
          <option value="newest">Sort: Newest First</option>
          <option value="oldest">Sort: Oldest First</option>
        </select>

        <input
          type="date"
          aria-label="Submitted from date"
          value={dateFrom}
          onChange={(e) => {
            setDateFrom(e.target.value);
            setPage(1);
          }}
          className="px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
        />
        <input
          type="date"
          aria-label="Submitted to date"
          value={dateTo}
          onChange={(e) => {
            setDateTo(e.target.value);
            setPage(1);
          }}
          className="px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
        />
      </div>

      {/* Safe Bulk Bar (Reject / Expire only — never bulk approve) */}
      {selectedIds.length > 0 && (
        <div className="p-3 rounded-xl bg-indigo-50 dark:bg-indigo-950/30 border border-indigo-200 dark:border-indigo-800/50 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-indigo-900 dark:text-indigo-200">
            {selectedIds.length} request(s) selected
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="danger"
              size="sm"
              onClick={() => {
                setBulkModal({ action: 'REJECT' });
                setBulkReason('');
                setBulkConfirm(false);
              }}
            >
              Bulk Reject
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setBulkModal({ action: 'EXPIRE' });
                setBulkReason('');
                setBulkConfirm(false);
              }}
            >
              Mark Expired
            </Button>
          </div>
        </div>
      )}

      {/* Applications Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-4 py-3 w-8">Sel</th>
                <th className="px-4 py-3">Applicant</th>
                <th className="px-4 py-3">Store</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Email Delivery</th>
                <th className="px-4 py-3">Submitted</th>
                <th className="px-4 py-3 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-slate-400">Loading applications...</td></tr>
              ) : items.length === 0 ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-slate-400">No Staff registration requests match your filters.</td></tr>
              ) : (
                items.map((row) => {
                  const meta = STATUS_BADGES[row.status] || { variant: 'neutral', label: row.status };
                  return (
                    <tr key={row.id} className="hover:bg-slate-50/70 dark:hover:bg-white/[0.02]">
                      <td className="px-4 py-3.5">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(row.id)}
                          onChange={() => toggleSelect(row.id)}
                          aria-label={`Select ${row.reference_code}`}
                        />
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{row.full_name}</div>
                        <div className="font-mono text-[11px] text-slate-500">{row.email} • {row.reference_code}</div>
                        {row.employee_id && <div className="text-[10px] font-mono text-slate-400">EMP: {row.employee_id}</div>}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-medium text-slate-800 dark:text-slate-200">
                          {row.final_store_name || row.requested_store_name}
                        </div>
                        {!row.store_has_active_manager && row.status === 'PENDING_MANAGER_VERIFICATION' && (
                          <div className="text-[10px] text-amber-600 dark:text-amber-400 font-medium mt-0.5 flex items-center gap-1">
                            <ShieldAlert className="w-3 h-3" />
                            <span>No active manager</span>
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <Badge variant={meta.variant} size="sm">{meta.label}</Badge>
                      </td>
                      <td className="px-4 py-3.5">
                        {row.latest_email_status ? (
                          <Badge
                            variant={row.latest_email_status === 'SENT' ? 'success' : row.latest_email_status === 'FAILED' ? 'danger' : 'warning'}
                            size="sm"
                          >
                            {row.latest_email_status}
                          </Badge>
                        ) : '—'}
                      </td>
                      <td className="px-4 py-3.5 font-mono text-[11px] text-slate-500">
                        {new Date(row.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Button variant="secondary" size="sm" icon={Eye} onClick={() => openDetail(row.id)}>
                          Review
                        </Button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="px-5 py-3 border-t border-slate-100 dark:border-white/[0.06] flex items-center justify-between text-xs text-slate-500">
          <span>Total: {total} request(s) • Page {page} of {totalPages}</span>
          <div className="flex gap-1.5">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Prev</Button>
            <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</Button>
          </div>
        </div>
      </div>

      {/* Application Detail & Approval Modal */}
      <Modal
        isOpen={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail ? `Application ${detail.reference_code}` : 'Application Details'}
      >
        {detail && (
          <div className="space-y-4 text-xs max-h-[75vh] overflow-y-auto pr-1">
            <div className="grid grid-cols-2 gap-3 p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.08]">
              <div>
                <div className="text-[10px] font-mono text-slate-400">APPLICANT</div>
                <div className="font-semibold text-slate-900 dark:text-white mt-0.5">{detail.full_name}</div>
                <div className="text-slate-500 font-mono">{detail.email}</div>
                <div className="text-slate-500 font-mono">{detail.phone}</div>
              </div>
              <div>
                <div className="text-[10px] font-mono text-slate-400">ATTRIBUTES</div>
                <div className="mt-0.5">Age: <strong className="font-mono">{detail.age || 'Redacted'}</strong></div>
                <div>Employee ID: <strong className="font-mono">{detail.employee_id || '—'}</strong></div>
                <div>Email Verified: <strong>{detail.email_verified ? 'Yes' : 'No'}</strong></div>
              </div>
            </div>

            {detail.manager_verified_at && (
              <div className="p-3 rounded-xl bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200 dark:border-emerald-900/60">
                <div className="font-semibold text-emerald-900 dark:text-emerald-200">
                  Manager Verification: {detail.manager_decision} ({detail.manager_verified_by_name})
                </div>
                {detail.manager_notes && <div className="mt-1 text-emerald-800 dark:text-emerald-300">{detail.manager_notes}</div>}
              </div>
            )}

            {manualFallbackUrl && (
              <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800/60 space-y-1.5">
                <div className="font-semibold text-amber-900 dark:text-amber-200">
                  Authorized Manual Activation Fallback (SMTP Failed)
                </div>
                <div className="flex items-center gap-2">
                  <code className="flex-1 p-1.5 rounded bg-white dark:bg-obsidian-950 font-mono text-[11px] break-all">
                    {manualFallbackUrl}
                  </code>
                  <Button
                    size="sm"
                    variant="outline"
                    icon={Copy}
                    onClick={() => navigator.clipboard.writeText(manualFallbackUrl)}
                  >
                    Copy
                  </Button>
                </div>
              </div>
            )}

            {/* Review Controls for Pending Applications */}
            {detail.email_verified && !['APPROVED', 'REJECTED', 'EXPIRED'].includes(detail.status) && (
              <div className="p-3.5 rounded-xl border border-slate-200 dark:border-white/[0.08] space-y-3">
                <div>
                  <label className="block text-[11px] font-medium mb-1">Final Assigned Store</label>
                  <select
                    value={approveStoreId}
                    onChange={(e) => setApproveStoreId(e.target.value)}
                    className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
                  >
                    {stores.filter((s) => s.is_active).map((s) => (
                      <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
                    ))}
                  </select>
                </div>

                {detail.status === 'PENDING_MANAGER_VERIFICATION' && (
                  <label className="flex items-start gap-2 cursor-pointer p-2 rounded-lg bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200/70">
                    <input
                      type="checkbox"
                      checked={overrideManager}
                      onChange={(e) => setOverrideManager(e.target.checked)}
                      className="mt-0.5"
                    />
                    <span className="text-[11px] text-amber-900 dark:text-amber-200">
                      Authorized Manager Verification Override {!detail.store_has_active_manager ? '(Store has no active Manager)' : '(Requires documented admin notes below)'}
                    </span>
                  </label>
                )}

                <div>
                  <label className="block text-[11px] font-medium mb-1">Administrative Notes</label>
                  <textarea
                    rows={2}
                    value={approveNotes}
                    onChange={(e) => setApproveNotes(e.target.value)}
                    placeholder="Document verification or store assignment notes..."
                    className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
                  />
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button variant="primary" size="sm" icon={CheckCircle2} loading={busyAction} onClick={handleApprove}>
                    Approve & Create Staff Account
                  </Button>
                </div>

                <div className="pt-2 border-t border-slate-100 dark:border-white/[0.06] space-y-2">
                  <input
                    type="text"
                    value={rejectReason}
                    onChange={(e) => setRejectReason(e.target.value)}
                    placeholder="Rejection reason (required to reject)..."
                    className="w-full px-3 py-1.5 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
                  />
                  <Button variant="danger" size="sm" icon={XCircle} loading={busyAction} onClick={handleReject}>
                    Reject Application
                  </Button>
                </div>
              </div>
            )}

            {/* Resend / Retention Actions */}
            <div className="flex flex-wrap gap-2">
              {detail.status === 'PENDING_EMAIL_VERIFICATION' && (
                <Button variant="outline" size="sm" icon={Mail} loading={busyAction} onClick={handleResendVerification}>
                  Resend Verification Email
                </Button>
              )}
              {detail.status === 'APPROVED' && detail.requires_password_setup && (
                <Button variant="primary" size="sm" icon={Send} loading={busyAction} onClick={handleResendInvitation}>
                  Resend Fresh Activation Invitation
                </Button>
              )}
              {['REJECTED', 'EXPIRED'].includes(detail.status) && !detail.anonymized_at && (
                <Button variant="outline" size="sm" icon={Trash2} loading={busyAction} onClick={handleAnonymize}>
                  Anonymize PII
                </Button>
              )}
            </div>

            {/* Email Deliveries */}
            {detail.email_deliveries?.length > 0 && (
              <div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400 mb-2">Email Delivery Attempts</div>
                <div className="space-y-1.5">
                  {detail.email_deliveries.map((d) => (
                    <div key={d.id} className="p-2 rounded-lg bg-slate-50 dark:bg-obsidian-850 flex items-center justify-between gap-2">
                      <div>
                        <span className="font-mono font-semibold">{d.email_type}</span> • {d.attempts} attempt(s)
                        {d.error_reason && <div className="text-rose-500 text-[11px]">{d.error_reason}</div>}
                      </div>
                      <Badge variant={d.status === 'SENT' ? 'success' : d.status === 'FAILED' ? 'danger' : 'warning'} size="sm">
                        {d.status}
                      </Badge>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Audit History */}
            {detail.audit_history?.length > 0 && (
              <div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400 mb-2">Audit Log History</div>
                <div className="space-y-1.5 max-h-40 overflow-y-auto">
                  {detail.audit_history.map((a) => (
                    <div key={a.id} className="p-2 rounded-lg border border-slate-100 dark:border-white/[0.06] flex justify-between gap-2 text-[11px]">
                      <div>
                        <span className="font-mono font-semibold">{a.action}</span> by {a.actor_name}
                      </div>
                      <span className="font-mono text-slate-400">{new Date(a.created_at).toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>

      {/* Bulk Confirmation Modal */}
      <Modal
        isOpen={Boolean(bulkModal)}
        onClose={() => setBulkModal(null)}
        title={`Confirm Bulk ${bulkModal?.action || ''}`}
      >
        {bulkModal && (
          <form onSubmit={handleBulkSubmit} className="space-y-4 text-xs">
            <p className="text-slate-600 dark:text-slate-300">
              This will apply <strong>{bulkModal.action}</strong> individually to {selectedIds.length} selected request(s) and create separate audit log entries for each updated record. Approved requests are skipped.
            </p>
            <div>
              <label className="block font-medium mb-1">Reason / Audit Note</label>
              <input
                type="text"
                value={bulkReason}
                onChange={(e) => setBulkReason(e.target.value)}
                placeholder="Reason recorded on each application audit entry..."
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>
            <label className="flex items-center gap-2 cursor-pointer">
              <input
                type="checkbox"
                checked={bulkConfirm}
                onChange={(e) => setBulkConfirm(e.target.checked)}
              />
              <span>I confirm executing this bulk {bulkModal.action.toLowerCase()} operation.</span>
            </label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => setBulkModal(null)}>Cancel</Button>
              <Button type="submit" variant="danger" disabled={!bulkConfirm} loading={busyAction}>
                Execute Bulk {bulkModal.action}
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
