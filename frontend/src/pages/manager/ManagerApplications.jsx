import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Eye,
  Search,
  Send,
  Star,
  UserCheck,
  XCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';
import { useAuth } from '../../context/AuthContext';

const APP_BADGES = {
  SUBMITTED: { variant: 'info', label: 'New' },
  UNDER_REVIEW: { variant: 'primary', label: 'Under Review' },
  SHORTLISTED: { variant: 'purple', label: 'Shortlisted' },
  ACCEPTED: { variant: 'success', label: 'Accepted' },
  REJECTED: { variant: 'danger', label: 'Rejected' },
  WITHDRAWN: { variant: 'neutral', label: 'Withdrawn' },
};

export const ManagerApplications = () => {
  const [searchParams] = useSearchParams();
  const initialVacancyId = searchParams.get('vacancy_id') || '';
  const { currentStore } = useAuth();

  const [summary, setSummary] = useState(null);
  const [applications, setApplications] = useState([]);
  const [vacancies, setVacancies] = useState([]);
  const [loading, setLoading] = useState(true);

  const [vacancyFilter, setVacancyFilter] = useState(initialVacancyId);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');
  const [manualFallbackUrl, setManualFallbackUrl] = useState('');

  // Detail modal
  const [detail, setDetail] = useState(null);
  const [notes, setNotes] = useState('');
  const [rejectReason, setRejectReason] = useState('');
  const [confirmDialog, setConfirmDialog] = useState(null); // { mode: 'ACCEPT' | 'REJECT' | 'CANCEL' }
  const [cancelReason, setCancelReason] = useState('');
  const [restoreOpening, setRestoreOpening] = useState(true);
  const [busy, setBusy] = useState(false);

  const loadData = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = {};
      if (vacancyFilter) params.vacancy_id = vacancyFilter;
      if (statusFilter) params.status = statusFilter;
      if (search.trim()) params.search = search.trim();

      const [appRes, vacRes] = await Promise.all([
        api.get('/manager/applications', { params }),
        api.get('/manager/vacancies'),
      ]);
      setSummary(appRes.data?.summary || null);
      setApplications(appRes.data?.items || []);
      setVacancies(vacRes.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load store applications.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [vacancyFilter, statusFilter, currentStore?.id]);

  const openDetail = async (id) => {
    setErrorMsg('');
    setManualFallbackUrl('');
    setConfirmDialog(null);
    try {
      const res = await api.get(`/manager/applications/${id}`);
      setDetail(res.data);
      setNotes(res.data.manager_notes || '');
      setRejectReason('');
      loadData();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to inspect candidate application.');
    }
  };

  const handleShortlist = async () => {
    if (!detail) return;
    setBusy(true);
    setErrorMsg('');
    try {
      await api.patch(`/manager/applications/${detail.id}/shortlist`, {
        manager_notes: notes.trim() || null,
      });
      setSuccessMsg(`Shortlisted ${detail.full_name} for ${detail.job_title}.`);
      await openDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Shortlist failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmAccept = async () => {
    if (!detail) return;
    setBusy(true);
    setErrorMsg('');
    setManualFallbackUrl('');
    try {
      const res = await api.post(`/manager/applications/${detail.id}/accept`, {
        manager_notes: notes.trim() || null,
      });
      const sent = res.data?.email_delivery?.sent;
      setSuccessMsg(
        sent
          ? `Accepted ${detail.full_name} (@${res.data.username}). Staff account provisioned and activation link emailed.`
          : `Accepted ${detail.full_name} (@${res.data.username}). SMTP did not deliver — share the fallback activation link securely.`
      );
      if (res.data?.manual_activation_url) {
        setManualFallbackUrl(res.data.manual_activation_url);
      }
      setConfirmDialog(null);
      await openDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Acceptance failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmReject = async () => {
    if (!detail || rejectReason.trim().length < 3) {
      setErrorMsg('Please enter a rejection reason (at least 3 characters).');
      return;
    }
    setBusy(true);
    setErrorMsg('');
    try {
      await api.post(`/manager/applications/${detail.id}/reject`, {
        reason: rejectReason.trim(),
        manager_notes: notes.trim() || null,
      });
      setSuccessMsg(`Rejected application ${detail.reference_code}.`);
      setConfirmDialog(null);
      await openDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Rejection failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmCancelAccepted = async () => {
    if (!detail || cancelReason.trim().length < 3) {
      setErrorMsg('Provide a cancellation reason.');
      return;
    }
    setBusy(true);
    setErrorMsg('');
    try {
      const res = await api.post(`/manager/applications/${detail.id}/cancel`, {
        reason: cancelReason.trim(),
        restore_opening: restoreOpening,
      });
      setSuccessMsg(res.data?.message || 'Accepted offer cancelled.');
      setConfirmDialog(null);
      await openDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Cancellation failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleResendInvitation = async () => {
    if (!detail) return;
    setBusy(true);
    setErrorMsg('');
    setManualFallbackUrl('');
    try {
      const res = await api.post(`/manager/applications/${detail.id}/resend-invitation`);
      const sent = res.data?.email_delivery?.sent;
      setSuccessMsg(
        sent
          ? 'Fresh invitation issued (old links invalidated) and emailed.'
          : 'Fresh invitation issued (old links invalidated). Copy manual fallback URL below.'
      );
      if (res.data?.manual_activation_url) {
        setManualFallbackUrl(res.data.manual_activation_url);
      }
      await openDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to resend invitation.');
    } finally {
      setBusy(false);
    }
  };

  const handleDownloadResume = async (appId, filename) => {
    try {
      const res = await api.get(`/recruitment/resumes/${appId}`, { responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename || `resume_${appId}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Unable to download candidate resume.');
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              Candidate Applications
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 font-bold uppercase">
              {currentStore?.code || 'STORE'}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Review verified applicants for {currentStore?.name || 'your store'}. Accepting an applicant creates their Staff account and sends a password activation link.
          </p>
        </div>
      </div>

      {/* KPI Cards */}
      {summary && (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          {[
            { label: 'Total Verified', val: summary.total, f: '' },
            { label: 'New', val: summary.new_submitted, f: 'SUBMITTED' },
            { label: 'Under Review', val: summary.under_review, f: 'UNDER_REVIEW' },
            { label: 'Shortlisted', val: summary.shortlisted, f: 'SHORTLISTED' },
            { label: 'Accepted', val: summary.accepted, f: 'ACCEPTED' },
            { label: 'Rejected', val: summary.rejected, f: 'REJECTED' },
          ].map((c) => (
            <button
              key={c.label}
              type="button"
              onClick={() => setStatusFilter(c.f)}
              className={`p-3.5 rounded-xl border text-left transition ${
                statusFilter === c.f
                  ? 'bg-emerald-50/70 dark:bg-emerald-950/30 border-emerald-400'
                  : 'bg-white dark:bg-obsidian-900 border-slate-200/80 dark:border-white/[0.08]'
              }`}
            >
              <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">{c.label}</div>
              <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-1">{c.val}</div>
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

      {/* Filter Bar */}
      <div className="flex flex-col md:flex-row gap-3">
        <select
          aria-label="Filter by vacancy"
          value={vacancyFilter}
          onChange={(e) => setVacancyFilter(e.target.value)}
          className="px-3 py-2 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg"
        >
          <option value="">All Store Vacancies</option>
          {vacancies.map((v) => (
            <option key={v.id} value={v.id}>{v.job_title} ({v.openings_remaining}/{v.openings_total})</option>
          ))}
        </select>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadData();
          }}
          className="flex flex-1 gap-2"
        >
          <div className="relative flex-1 max-w-sm">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search applicant name, email, skills..."
              className="w-full pl-8 pr-3 py-2 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg"
            />
          </div>
          <Button type="submit" variant="secondary" size="sm">Search</Button>
        </form>
      </div>

      {/* Applications Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Applicant</th>
                <th className="px-5 py-3">Applied Position</th>
                <th className="px-5 py-3">Skills / Exp</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Applied Date</th>
                <th className="px-5 py-3 text-right">Review</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-slate-400">Loading applications...</td></tr>
              ) : applications.length === 0 ? (
                <tr><td colSpan={6} className="px-5 py-10 text-center text-slate-400">No verified candidate applications match your filter.</td></tr>
              ) : (
                applications.map((a) => {
                  const meta = APP_BADGES[a.status] || { variant: 'neutral', label: a.status };
                  return (
                    <tr key={a.id} className="hover:bg-slate-50/70 dark:hover:bg-white/[0.02]">
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{a.full_name}</div>
                        <div className="font-mono text-[11px] text-slate-500">{a.email} • {a.phone}</div>
                      </td>
                      <td className="px-5 py-3.5">
                        <div className="font-medium text-slate-800 dark:text-slate-200">{a.job_title}</div>
                        <div className="font-mono text-[10px] text-slate-400">{a.reference_code}</div>
                      </td>
                      <td className="px-5 py-3.5 max-w-xs truncate text-slate-500">
                        {a.skills || a.previous_experience || '—'}
                      </td>
                      <td className="px-5 py-3.5">
                        <Badge variant={meta.variant} size="sm">{meta.label}</Badge>
                        {a.latest_email_status === 'FAILED' && (
                          <div className="text-[10px] text-rose-500 mt-0.5">Email Failed</div>
                        )}
                      </td>
                      <td className="px-5 py-3.5 font-mono text-[11px] text-slate-500">
                        {new Date(a.created_at).toLocaleDateString()}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <Button variant="secondary" size="sm" icon={Eye} onClick={() => openDetail(a.id)}>
                          Inspect
                        </Button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Candidate Detail & Selection Modal */}
      <Modal
        isOpen={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail ? `${detail.full_name} • ${detail.reference_code}` : 'Application'}
      >
        {detail && (
          <div className="space-y-4 text-xs max-h-[75vh] overflow-y-auto pr-1">
            <div className="grid grid-cols-2 gap-3 p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.08]">
              <div>
                <div className="text-[10px] font-mono text-slate-400">CANDIDATE</div>
                <div className="font-semibold text-slate-900 dark:text-white mt-0.5">{detail.full_name} (Age {detail.age})</div>
                <div className="font-mono text-slate-500">{detail.email}</div>
                <div className="font-mono text-slate-500">{detail.phone}</div>
              </div>
              <div>
                <div className="text-[10px] font-mono text-slate-400">VACANCY CAPACITY</div>
                <div className="font-semibold text-slate-900 dark:text-white mt-0.5">{detail.job_title}</div>
                <div className="font-mono text-slate-500">
                  {detail.vacancy_openings_remaining} / {detail.vacancy_openings_total} openings left ({detail.vacancy_status})
                </div>
                <div className="text-emerald-600 font-medium mt-0.5">Email Verified</div>
              </div>
            </div>

            {(detail.skills || detail.previous_experience || detail.additional_info || detail.has_resume) && (
              <div className="space-y-2 p-3 rounded-xl border border-slate-200/70 dark:border-white/[0.08]">
                {detail.skills && <div><strong>Skills:</strong> {detail.skills}</div>}
                {detail.previous_experience && <div><strong>Experience:</strong> {detail.previous_experience}</div>}
                {detail.additional_info && <div><strong>Notes:</strong> {detail.additional_info}</div>}
                {detail.has_resume && (
                  <Button
                    variant="outline"
                    size="sm"
                    icon={Download}
                    onClick={() => handleDownloadResume(detail.id, detail.resume_filename)}
                  >
                    Download Resume ({detail.resume_filename})
                  </Button>
                )}
              </div>
            )}

            {manualFallbackUrl && (
              <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 space-y-1.5">
                <div className="font-semibold text-amber-900 dark:text-amber-200">
                  Manual Activation Fallback (SMTP Failed)
                </div>
                <div className="flex items-center gap-2">
                  <code className="flex-1 p-1.5 rounded bg-white dark:bg-obsidian-950 font-mono text-[11px] break-all">
                    {manualFallbackUrl}
                  </code>
                  <Button size="sm" variant="outline" icon={Copy} onClick={() => navigator.clipboard.writeText(manualFallbackUrl)}>
                    Copy
                  </Button>
                </div>
              </div>
            )}

            {/* Review Controls */}
            {['SUBMITTED', 'UNDER_REVIEW', 'SHORTLISTED'].includes(detail.status) && (
              <div className="p-3.5 rounded-xl border border-slate-200 dark:border-white/[0.08] space-y-3">
                <div>
                  <label className="block font-medium mb-1">Private Manager Notes</label>
                  <textarea
                    rows={2}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Interview score, availability notes (never shown publicly)..."
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
                  />
                </div>

                {confirmDialog?.mode === 'ACCEPT' ? (
                  <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-300 space-y-2">
                    <p className="font-semibold text-emerald-900 dark:text-emerald-200">
                      Confirm Hiring Acceptance
                    </p>
                    <p>
                      Accepting <strong>{detail.full_name}</strong> consumes 1 vacancy opening, creates their STAFF account for <strong>{detail.store_name}</strong>, and sends a single-use password activation email.
                    </p>
                    <div className="flex gap-2">
                      <Button variant="primary" size="sm" loading={busy} onClick={handleConfirmAccept}>
                        Confirm Accept &amp; Provision Account
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setConfirmDialog(null)}>Cancel</Button>
                    </div>
                  </div>
                ) : confirmDialog?.mode === 'REJECT' ? (
                  <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-300 space-y-2">
                    <p className="font-semibold text-rose-900 dark:text-rose-200">Confirm Application Rejection</p>
                    <input
                      type="text"
                      value={rejectReason}
                      onChange={(e) => setRejectReason(e.target.value)}
                      placeholder="Rejection reason (included in candidate email)..."
                      className="w-full px-3 py-1.5 bg-white dark:bg-obsidian-950 border border-rose-200 rounded-lg"
                    />
                    <div className="flex gap-2">
                      <Button variant="danger" size="sm" loading={busy} onClick={handleConfirmReject}>Confirm Rejection</Button>
                      <Button variant="ghost" size="sm" onClick={() => setConfirmDialog(null)}>Cancel</Button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    <Button variant="secondary" size="sm" icon={Star} loading={busy} onClick={handleShortlist}>
                      Shortlist
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      icon={UserCheck}
                      disabled={detail.vacancy_openings_remaining <= 0}
                      onClick={() => setConfirmDialog({ mode: 'ACCEPT' })}
                    >
                      Accept Candidate
                    </Button>
                    <Button
                      variant="danger"
                      size="sm"
                      icon={XCircle}
                      onClick={() => setConfirmDialog({ mode: 'REJECT' })}
                    >
                      Reject Candidate
                    </Button>
                  </div>
                )}
              </div>
            )}

            {/* Accepted but pending activation controls */}
            {detail.status === 'ACCEPTED' && detail.requires_password_setup && (
              <div className="p-3.5 rounded-xl border border-slate-200 dark:border-white/[0.08] space-y-3">
                <div className="flex flex-wrap gap-2">
                  <Button variant="primary" size="sm" icon={Send} loading={busy} onClick={handleResendInvitation}>
                    Resend Activation Link (Rotates Token)
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setConfirmDialog({ mode: 'CANCEL' })}
                  >
                    Cancel Unactivated Offer
                  </Button>
                </div>

                {confirmDialog?.mode === 'CANCEL' && (
                  <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/30 border border-rose-200 space-y-2">
                    <input
                      type="text"
                      value={cancelReason}
                      onChange={(e) => setCancelReason(e.target.value)}
                      placeholder="Reason for cancelling offer..."
                      className="w-full px-3 py-1.5 bg-white dark:bg-obsidian-950 border border-rose-200 rounded-lg"
                    />
                    <label className="flex items-center gap-2 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={restoreOpening}
                        onChange={(e) => setRestoreOpening(e.target.checked)}
                      />
                      <span>Restore 1 vacancy opening back to capacity</span>
                    </label>
                    <div className="flex gap-2">
                      <Button variant="danger" size="sm" loading={busy} onClick={handleConfirmCancelAccepted}>
                        Confirm Cancel Offer
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setConfirmDialog(null)}>Close</Button>
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* Email Deliveries */}
            {detail.email_deliveries?.length > 0 && (
              <div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400 mb-1.5">Email Deliveries</div>
                <div className="space-y-1">
                  {detail.email_deliveries.map((d) => (
                    <div key={d.id} className="p-2 rounded-lg bg-slate-50 dark:bg-obsidian-850 flex justify-between items-center">
                      <div>
                        <span className="font-mono font-semibold">{d.email_type}</span> ({d.attempts} attempt)
                        {d.error_reason && <div className="text-rose-500">{d.error_reason}</div>}
                      </div>
                      <Badge variant={d.status === 'SENT' ? 'success' : 'danger'} size="sm">{d.status}</Badge>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Audit History */}
            {detail.audit_history?.length > 0 && (
              <div>
                <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400 mb-1.5">Audit Log</div>
                <div className="space-y-1 max-h-36 overflow-y-auto">
                  {detail.audit_history.map((l) => (
                    <div key={l.id} className="p-2 rounded border border-slate-100 dark:border-white/[0.06] flex justify-between text-[11px]">
                      <span><strong>{l.action}</strong> by {l.actor_name}</span>
                      <span className="font-mono text-slate-400">{new Date(l.created_at).toLocaleString()}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
};
