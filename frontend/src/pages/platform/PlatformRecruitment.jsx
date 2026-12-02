import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  Check,
  Copy,
  Eye,
  PauseCircle,
  PlayCircle,
  RefreshCw,
  Search,
  Send,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';

export const PlatformRecruitment = () => {
  const [overview, setOverview] = useState(null);
  const [vacancies, setVacancies] = useState([]);
  const [applications, setApplications] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [stores, setStores] = useState([]);
  const [loading, setLoading] = useState(true);

  const [tab, setTab] = useState('vacancies'); // vacancies | applications | audit
  const [storeFilter, setStoreFilter] = useState('');
  const [search, setSearch] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Inspection / Override modal
  const [detail, setDetail] = useState(null);
  const [overrideReason, setOverrideReason] = useState('');
  const [manualFallbackUrl, setManualFallbackUrl] = useState('');
  const [busy, setBusy] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = {};
      if (storeFilter) params.store_id = storeFilter;
      if (search.trim()) params.search = search.trim();

      const [ovRes, vacRes, appRes, logRes, storeRes] = await Promise.all([
        api.get('/platform/recruitment/overview'),
        api.get('/platform/recruitment/vacancies', { params }),
        api.get('/platform/recruitment/applications', { params }),
        api.get('/platform/recruitment/audit-logs', { params: storeFilter ? { store_id: storeFilter } : {} }),
        api.get('/platform/stores'),
      ]);
      setOverview(ovRes.data);
      setVacancies(vacRes.data || []);
      setApplications(appRes.data || []);
      setAuditLogs(logRes.data || []);
      setStores(storeRes.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load platform recruitment oversight data.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [storeFilter]);

  const handleVacancyControl = async (v, action) => {
    const reason = action === 'pause' || action === 'close' ? window.prompt(`Administrative reason to ${action} '${v.job_title}':`) : null;
    if ((action === 'pause' || action === 'close') && !reason) return;
    setErrorMsg('');
    try {
      await api.patch(`/platform/recruitment/vacancies/${v.id}/status`, { action, reason });
      setSuccessMsg(`Vacancy '${v.job_title}' (${v.store_name}) updated (${action}).`);
      loadAll();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || `Failed to ${action} vacancy.`);
    }
  };

  const openAppDetail = async (id) => {
    setErrorMsg('');
    setManualFallbackUrl('');
    setOverrideReason('');
    try {
      const res = await api.get(`/platform/recruitment/applications/${id}`);
      setDetail(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load application details.');
    }
  };

  const handleOverride = async (action) => {
    if (!detail || overrideReason.trim().length < 5) {
      setErrorMsg('Provide a documented administrative justification (at least 5 characters) for an override.');
      return;
    }
    setBusy(true);
    setErrorMsg('');
    setManualFallbackUrl('');
    try {
      const res = await api.post(`/platform/recruitment/applications/${detail.id}/override`, {
        action,
        reason: overrideReason.trim(),
      });
      setSuccessMsg(`Administrative override (${action}) executed for ${detail.reference_code}.`);
      if (res.data?.manual_activation_url) {
        setManualFallbackUrl(res.data.manual_activation_url);
      }
      await openAppDetail(detail.id);
      loadAll();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Override action failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleAdminResendInvite = async () => {
    if (!detail) return;
    setBusy(true);
    try {
      const res = await api.post(`/platform/recruitment/applications/${detail.id}/resend-invitation`);
      setSuccessMsg('Fresh invitation issued.');
      if (res.data?.manual_activation_url) {
        setManualFallbackUrl(res.data.manual_activation_url);
      }
      await openAppDetail(detail.id);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to resend invitation.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Global Recruitment Oversight
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Monitor store vacancies, remaining openings, application pipelines, and audit logs across all active retail tenants.
          </p>
        </div>
        <Button variant="secondary" size="sm" icon={RefreshCw} onClick={loadAll}>
          Refresh
        </Button>
      </div>

      {overview && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3">
          {[
            { label: 'Total Vacancies', val: overview.total_vacancies },
            { label: 'Published', val: overview.published_vacancies },
            { label: 'Remaining Openings', val: `${overview.remaining_openings}/${overview.total_openings}` },
            { label: 'Verified Applications', val: overview.total_verified_applications },
            { label: 'Accepted', val: overview.accepted_applications },
            { label: 'Rejected', val: overview.rejected_applications },
          ].map((k) => (
            <div key={k.label} className="p-3.5 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
              <div className="text-[10px] font-mono uppercase text-slate-400">{k.label}</div>
              <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-1">{k.val}</div>
            </div>
          ))}
        </div>
      )}

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 flex items-center gap-2 text-xs text-rose-700">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 flex items-center gap-2 text-xs text-emerald-700">
          <Check className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Tabs & Filters */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex gap-1.5">
          {[
            { id: 'vacancies', label: `Vacancies (${vacancies.length})` },
            { id: 'applications', label: `Applications (${applications.length})` },
            { id: 'audit', label: `Audit History (${auditLogs.length})` },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => setTab(t.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                tab === t.id
                  ? 'bg-indigo-600 text-white'
                  : 'bg-white dark:bg-obsidian-900 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-white/[0.08]'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-2">
          <select
            value={storeFilter}
            onChange={(e) => setStoreFilter(e.target.value)}
            className="px-3 py-1.5 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg"
          >
            <option value="">All Stores</option>
            {stores.map((s) => (
              <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
            ))}
          </select>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadAll();
            }}
            className="flex gap-2"
          >
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search title, store, candidate..."
                className="pl-8 pr-3 py-1.5 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>
            <Button type="submit" variant="secondary" size="sm">Filter</Button>
          </form>
        </div>
      </div>

      {/* Content */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card overflow-hidden">
        <div className="overflow-x-auto">
          {tab === 'vacancies' ? (
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 font-mono uppercase text-[10px]">
                <tr>
                  <th className="px-5 py-3">Vacancy</th>
                  <th className="px-5 py-3">Store</th>
                  <th className="px-5 py-3">Openings</th>
                  <th className="px-5 py-3">Verified Applicants</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Governance</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
                {loading ? (
                  <tr><td colSpan={6} className="px-5 py-8 text-center text-slate-400">Loading...</td></tr>
                ) : vacancies.length === 0 ? (
                  <tr><td colSpan={6} className="px-5 py-8 text-center text-slate-400">No vacancies found.</td></tr>
                ) : (
                  vacancies.map((v) => (
                    <tr key={v.id}>
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{v.job_title}</div>
                        <div className="font-mono text-[11px] text-slate-400">{v.reference_code} • {v.employment_type}</div>
                      </td>
                      <td className="px-5 py-3.5">{v.store_name} ({v.store_code})</td>
                      <td className="px-5 py-3.5 font-mono">{v.openings_remaining} / {v.openings_total}</td>
                      <td className="px-5 py-3.5 font-mono">{v.verified_applicant_count}</td>
                      <td className="px-5 py-3.5"><Badge variant="info" size="sm">{v.effective_status}</Badge></td>
                      <td className="px-5 py-3.5 text-right space-x-1.5">
                        {v.status === 'PUBLISHED' && (
                          <Button variant="outline" size="sm" icon={PauseCircle} onClick={() => handleVacancyControl(v, 'pause')}>
                            Pause
                          </Button>
                        )}
                        {v.status === 'PAUSED' && (
                          <Button variant="primary" size="sm" icon={PlayCircle} onClick={() => handleVacancyControl(v, 'resume')}>
                            Resume
                          </Button>
                        )}
                        {v.status !== 'CLOSED' && (
                          <Button variant="danger" size="sm" icon={XCircle} onClick={() => handleVacancyControl(v, 'close')}>
                            Close
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          ) : tab === 'applications' ? (
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 font-mono uppercase text-[10px]">
                <tr>
                  <th className="px-5 py-3">Applicant</th>
                  <th className="px-5 py-3">Vacancy &amp; Store</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Email Delivery</th>
                  <th className="px-5 py-3 text-right">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
                {applications.length === 0 ? (
                  <tr><td colSpan={5} className="px-5 py-8 text-center text-slate-400">No applications found.</td></tr>
                ) : (
                  applications.map((a) => (
                    <tr key={a.id}>
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{a.full_name}</div>
                        <div className="font-mono text-[11px] text-slate-400">{a.email} • {a.reference_code}</div>
                      </td>
                      <td className="px-5 py-3.5">
                        <div>{a.job_title}</div>
                        <div className="text-[11px] text-slate-400">{a.store_name}</div>
                      </td>
                      <td className="px-5 py-3.5"><Badge variant="info" size="sm">{a.status}</Badge></td>
                      <td className="px-5 py-3.5">
                        {a.latest_email_status ? (
                          <Badge variant={a.latest_email_status === 'SENT' ? 'success' : 'danger'} size="sm">
                            {a.latest_email_status}
                          </Badge>
                        ) : '—'}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <Button variant="secondary" size="sm" icon={Eye} onClick={() => openAppDetail(a.id)}>
                          Inspect
                        </Button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 font-mono uppercase text-[10px]">
                <tr>
                  <th className="px-5 py-3">Action</th>
                  <th className="px-5 py-3">Store</th>
                  <th className="px-5 py-3">Actor</th>
                  <th className="px-5 py-3">Timestamp</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
                {auditLogs.map((l) => (
                  <tr key={l.id}>
                    <td className="px-5 py-3 font-mono font-semibold">{l.action}</td>
                    <td className="px-5 py-3">{l.store_name || '—'}</td>
                    <td className="px-5 py-3">{l.actor_name} ({l.actor_role || 'system'})</td>
                    <td className="px-5 py-3 font-mono text-slate-400">{new Date(l.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Platform Application Detail + Override Modal */}
      <Modal
        isOpen={Boolean(detail)}
        onClose={() => setDetail(null)}
        title={detail ? `Recruitment Inspection • ${detail.reference_code}` : 'Inspection'}
      >
        {detail && (
          <div className="space-y-4 text-xs max-h-[75vh] overflow-y-auto pr-1">
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 space-y-1">
              <div className="font-semibold text-slate-900 dark:text-white">{detail.full_name} ({detail.email})</div>
              <div>{detail.job_title} • {detail.store_name}</div>
              <div>Status: <strong>{detail.status}</strong></div>
            </div>

            {manualFallbackUrl && (
              <div className="p-3 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 space-y-1.5">
                <div className="font-semibold text-amber-900 dark:text-amber-200">Manual Activation Fallback</div>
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

            {detail.status === 'ACCEPTED' && detail.requires_password_setup && (
              <Button variant="primary" size="sm" icon={Send} loading={busy} onClick={handleAdminResendInvite}>
                Resend Fresh Activation Invitation
              </Button>
            )}

            {['SUBMITTED', 'UNDER_REVIEW', 'SHORTLISTED'].includes(detail.status) && (
              <div className="p-3.5 rounded-xl border border-amber-300/70 bg-amber-50/40 dark:bg-amber-950/20 space-y-2.5">
                <div className="flex items-center gap-1.5 font-semibold text-amber-900 dark:text-amber-200">
                  <ShieldAlert className="w-4 h-4" />
                  <span>Authorized Administrative Override</span>
                </div>
                <input
                  type="text"
                  value={overrideReason}
                  onChange={(e) => setOverrideReason(e.target.value)}
                  placeholder="Document required justification for Platform Admin override..."
                  className="w-full px-3 py-2 bg-white dark:bg-obsidian-950 border border-slate-200 rounded-lg"
                />
                <div className="flex gap-2">
                  <Button variant="primary" size="sm" loading={busy} onClick={() => handleOverride('ACCEPT')}>
                    Override: Accept &amp; Provision
                  </Button>
                  <Button variant="danger" size="sm" loading={busy} onClick={() => handleOverride('REJECT')}>
                    Override: Reject
                  </Button>
                </div>
              </div>
            )}

            {detail.email_deliveries?.length > 0 && (
              <div>
                <div className="text-[10px] font-mono uppercase text-slate-400 mb-1">Email Deliveries</div>
                <div className="space-y-1">
                  {detail.email_deliveries.map((d) => (
                    <div key={d.id} className="p-2 rounded bg-slate-50 dark:bg-obsidian-850 flex justify-between">
                      <span>{d.email_type} ({d.attempts}x)</span>
                      <Badge variant={d.status === 'SENT' ? 'success' : 'danger'} size="sm">{d.status}</Badge>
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
