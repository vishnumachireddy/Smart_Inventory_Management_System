import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  ClipboardCheck,
  Search,
  UserCheck,
  XCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';
import { useAuth } from '../../context/AuthContext';

const STATUS_META = {
  PENDING_MANAGER_VERIFICATION: { variant: 'warning', label: 'Needs Store Verification' },
  PENDING_ADMIN_APPROVAL: { variant: 'info', label: 'Verified • Awaiting Admin' },
  APPROVED: { variant: 'success', label: 'Approved' },
  REJECTED: { variant: 'danger', label: 'Rejected' },
  EXPIRED: { variant: 'neutral', label: 'Expired' },
};

export const ManagerStaffRequests = () => {
  const { currentStore } = useAuth();
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('PENDING_MANAGER_VERIFICATION');
  const [search, setSearch] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Verify dialog
  const [verifyTarget, setVerifyTarget] = useState(null);
  const [verifyNotes, setVerifyNotes] = useState('');
  const [actionLoading, setActionLoading] = useState(false);

  // Reject dialog
  const [rejectTarget, setRejectTarget] = useState(null);
  const [rejectReason, setRejectReason] = useState('');
  const [rejectNotes, setRejectNotes] = useState('');

  const loadRequests = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = {};
      if (statusFilter && statusFilter !== 'ALL') params.status = statusFilter;
      if (search.trim()) params.search = search.trim();
      const res = await api.get('/manager/staff-requests', { params });
      setRequests(res.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load staff registration requests for your store.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRequests();
  }, [statusFilter, currentStore?.id]);

  const handleVerify = async (e) => {
    e.preventDefault();
    if (!verifyTarget) return;
    setActionLoading(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.post(`/manager/staff-requests/${verifyTarget.id}/verify`, {
        notes: verifyNotes.trim() || null,
      });
      setSuccessMsg(
        `Verified '${verifyTarget.full_name}' (${verifyTarget.reference_code}) for ${verifyTarget.requested_store_name}. Forwarded to Platform Admin for final approval.`
      );
      setVerifyTarget(null);
      setVerifyNotes('');
      loadRequests();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to verify store association.');
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async (e) => {
    e.preventDefault();
    if (!rejectTarget) return;
    if (rejectReason.trim().length < 3) {
      setErrorMsg('Please provide a clear rejection reason (at least 3 characters).');
      return;
    }
    setActionLoading(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.post(`/manager/staff-requests/${rejectTarget.id}/reject`, {
        reason: rejectReason.trim(),
        notes: rejectNotes.trim() || null,
      });
      setSuccessMsg(`Rejected '${rejectTarget.full_name}' (${rejectTarget.reference_code}). Applicant has been notified.`);
      setRejectTarget(null);
      setRejectReason('');
      setRejectNotes('');
      loadRequests();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to reject staff request.');
    } finally {
      setActionLoading(false);
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              Staff Verification Queue
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 font-bold uppercase">
              {currentStore?.code || 'STORE SCOPE'}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Confirm email-verified applicants belong to {currentStore?.name || 'your store'}. Final account provisioning requires Platform Admin approval.
          </p>
        </div>
      </div>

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

      {/* Filters */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {[
            { id: 'PENDING_MANAGER_VERIFICATION', label: 'Awaiting Verification' },
            { id: 'PENDING_ADMIN_APPROVAL', label: 'Verified (At Admin)' },
            { id: 'APPROVED', label: 'Approved' },
            { id: 'REJECTED', label: 'Rejected' },
            { id: 'ALL', label: 'All Verified Requests' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                statusFilter === tab.id
                  ? 'bg-emerald-600 text-white'
                  : 'bg-white dark:bg-obsidian-900 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-white/[0.08] hover:bg-slate-50'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadRequests();
          }}
          className="flex items-center gap-2"
        >
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, email, phone, ID..."
              className="pl-8 pr-3 py-1.5 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg text-slate-900 dark:text-white"
            />
          </div>
          <Button type="submit" variant="secondary" size="sm">
            Search
          </Button>
        </form>
      </div>

      {/* Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Applicant</th>
                <th className="px-5 py-3">Contact</th>
                <th className="px-5 py-3">Employee ID</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Verified Email</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-slate-400">
                    Loading store verification requests...
                  </td>
                </tr>
              ) : requests.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-slate-400">
                    <ClipboardCheck className="w-6 h-6 mx-auto mb-2 opacity-40" />
                    No email-verified registration requests match this filter for your store.
                  </td>
                </tr>
              ) : (
                requests.map((r) => {
                  const meta = STATUS_META[r.status] || { variant: 'neutral', label: r.status };
                  const canReview = r.status === 'PENDING_MANAGER_VERIFICATION';
                  return (
                    <tr key={r.id} className="hover:bg-slate-50/70 dark:hover:bg-white/[0.02]">
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{r.full_name}</div>
                        <div className="font-mono text-[11px] text-slate-400">{r.reference_code}</div>
                        {r.additional_info && (
                          <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 max-w-xs truncate" title={r.additional_info}>
                            {r.additional_info}
                          </div>
                        )}
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="text-slate-700 dark:text-slate-200 font-mono text-[11px]">{r.email}</div>
                        <div className="text-slate-400 font-mono text-[11px]">{r.phone}</div>
                      </td>
                      <td className="px-5 py-3.5 font-mono text-[11px] text-slate-600 dark:text-slate-300">
                        {r.employee_id || '—'}
                      </td>
                      <td className="px-5 py-3.5">
                        <Badge variant={meta.variant} size="sm">{meta.label}</Badge>
                        {r.manager_notes && (
                          <div className="text-[10px] text-slate-400 mt-1 max-w-[180px] truncate" title={r.manager_notes}>
                            Note: {r.manager_notes}
                          </div>
                        )}
                      </td>
                      <td className="px-5 py-3.5 font-mono text-[11px] text-slate-500">
                        {r.email_verified_at ? new Date(r.email_verified_at).toLocaleDateString() : 'Verified'}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        {canReview ? (
                          <div className="inline-flex items-center gap-1.5">
                            <Button
                              variant="primary"
                              size="sm"
                              icon={UserCheck}
                              onClick={() => {
                                setVerifyTarget(r);
                                setVerifyNotes('');
                                setErrorMsg('');
                              }}
                            >
                              Verify Store
                            </Button>
                            <Button
                              variant="danger"
                              size="sm"
                              icon={XCircle}
                              onClick={() => {
                                setRejectTarget(r);
                                setRejectReason('');
                                setRejectNotes('');
                                setErrorMsg('');
                              }}
                            >
                              Reject
                            </Button>
                          </div>
                        ) : (
                          <span className="text-[11px] font-mono text-slate-400">
                            {r.manager_verified_at ? `Reviewed ${new Date(r.manager_verified_at).toLocaleDateString()}` : 'Completed'}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Verify Modal */}
      <Modal
        isOpen={Boolean(verifyTarget)}
        onClose={() => setVerifyTarget(null)}
        title="Verify Store Association"
      >
        {verifyTarget && (
          <form onSubmit={handleVerify} className="space-y-4">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.08] text-xs space-y-1">
              <div className="font-semibold text-slate-900 dark:text-white">{verifyTarget.full_name}</div>
              <div className="font-mono text-slate-500">{verifyTarget.email} • {verifyTarget.phone}</div>
              {verifyTarget.employee_id && (
                <div className="font-mono text-slate-500">Employee ID: {verifyTarget.employee_id}</div>
              )}
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300">
              Confirming this association forwards the application to Platform Admin for final approval and account creation. Managers do not directly create or activate accounts through this workflow.
            </p>
            <div>
              <label htmlFor="mgr-verify-notes" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Internal Verification Note <span className="text-slate-400 font-normal">(optional)</span>
              </label>
              <textarea
                id="mgr-verify-notes"
                rows={3}
                value={verifyNotes}
                onChange={(e) => setVerifyNotes(e.target.value)}
                placeholder="e.g. Confirmed hire with floor supervisor for register 2..."
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="ghost" onClick={() => setVerifyTarget(null)}>Cancel</Button>
              <Button type="submit" variant="primary" loading={actionLoading} icon={CheckCircle2}>
                Confirm & Forward to Admin
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Reject Modal */}
      <Modal
        isOpen={Boolean(rejectTarget)}
        onClose={() => setRejectTarget(null)}
        title="Reject Store Association"
      >
        {rejectTarget && (
          <form onSubmit={handleReject} className="space-y-4">
            <div className="p-3 rounded-xl bg-rose-50/70 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/60 text-xs">
              Rejecting request <strong>{rejectTarget.reference_code}</strong> for <strong>{rejectTarget.full_name}</strong>.
            </div>
            <div>
              <label htmlFor="mgr-reject-reason" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Rejection Reason <span className="text-rose-500">*</span>
              </label>
              <textarea
                id="mgr-reject-reason"
                required
                minLength={3}
                rows={3}
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="Explain why this applicant is not associated with your store..."
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg text-slate-900 dark:text-white"
              />
            </div>
            <div>
              <label htmlFor="mgr-reject-notes" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Internal Notes <span className="text-slate-400 font-normal">(optional)</span>
              </label>
              <input
                id="mgr-reject-notes"
                type="text"
                value={rejectNotes}
                onChange={(e) => setRejectNotes(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="ghost" onClick={() => setRejectTarget(null)}>Cancel</Button>
              <Button type="submit" variant="danger" loading={actionLoading}>Confirm Rejection</Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
};
