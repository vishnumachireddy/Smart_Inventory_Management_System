import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  CheckCircle2,
  XCircle,
  MessageSquarePlus,
  Building2,
  User,
  Copy,
  Check,
  AlertCircle,
  Clock,
  ShieldCheck,
} from 'lucide-react';
import api from '../../services/api';
import { Card, Badge, Button } from '../../components/common/UIComponents';

const statusBadgeVariant = (status) => {
  switch (status) {
    case 'APPROVED':
      return 'success';
    case 'REJECTED':
      return 'danger';
    case 'INFORMATION_REQUESTED':
      return 'warning';
    case 'UNDER_REVIEW':
      return 'info';
    default:
      return 'purple';
  }
};

export const PlatformApplicationDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [app, setApp] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionNotes, setActionNotes] = useState('');
  const [processing, setProcessing] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [approvalResult, setApprovalResult] = useState(null);
  const [copiedUrl, setCopiedUrl] = useState(false);

  const loadDetail = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/platform/applications/${id}`);
      setApp(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Application not found.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [id]);

  const handleMarkReview = async () => {
    setProcessing(true);
    setErrorMsg('');
    try {
      await api.post(`/platform/applications/${id}/review`, { notes: actionNotes || 'Review started' });
      setActionNotes('');
      await loadDetail();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update status.');
    } finally {
      setProcessing(false);
    }
  };

  const handleRequestInfo = async () => {
    if (!actionNotes.trim()) {
      setErrorMsg('Please enter what additional information is required from the applicant.');
      return;
    }
    setProcessing(true);
    setErrorMsg('');
    try {
      await api.post(`/platform/applications/${id}/request-info`, { notes: actionNotes.trim() });
      setActionNotes('');
      await loadDetail();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to request additional info.');
    } finally {
      setProcessing(false);
    }
  };

  const handleReject = async () => {
    if (!actionNotes.trim()) {
      setErrorMsg('Please enter a rejection reason before declining.');
      return;
    }
    setProcessing(true);
    setErrorMsg('');
    try {
      await api.post(`/platform/applications/${id}/reject`, { reason: actionNotes.trim() });
      setActionNotes('');
      await loadDetail();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to reject application.');
    } finally {
      setProcessing(false);
    }
  };

  const handleApprove = async () => {
    setProcessing(true);
    setErrorMsg('');
    try {
      const res = await api.post(`/platform/applications/${id}/approve`, {
        notes: actionNotes.trim() || 'Verified and approved by Platform Administrator.',
      });
      setApprovalResult(res.data);
      setActionNotes('');
      await loadDetail();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Approval transaction failed.');
    } finally {
      setProcessing(false);
    }
  };

  const copyActivationLink = () => {
    if (!approvalResult?.activation_url) return;
    navigator.clipboard.writeText(approvalResult.activation_url);
    setCopiedUrl(true);
    setTimeout(() => setCopiedUrl(false), 3000);
  };

  if (loading) {
    return <div className="p-10 text-center text-xs text-slate-400">Loading application dossier...</div>;
  }

  if (!app) {
    return (
      <div className="p-8 text-center space-y-3">
        <p className="text-sm text-rose-500 font-medium">{errorMsg || 'Application not found.'}</p>
        <Button variant="outline" onClick={() => navigate('/platform/applications')}>Back to Applications</Button>
      </div>
    );
  }

  const canDecide = ['PENDING', 'UNDER_REVIEW', 'INFORMATION_REQUESTED'].includes(app.status);

  return (
    <div className="space-y-6 font-sans max-w-5xl">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div className="flex items-center gap-3">
          <button
            onClick={() => navigate('/platform/applications')}
            className="p-2 rounded-lg border border-slate-200 dark:border-white/[0.08] hover:bg-slate-100 dark:hover:bg-obsidian-800 transition"
          >
            <ArrowLeft className="w-4 h-4" />
          </button>
          <div>
            <div className="flex items-center gap-2.5">
              <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
                {app.store_name}
              </h1>
              <Badge variant={statusBadgeVariant(app.status)} size="sm">{app.status}</Badge>
            </div>
            <p className="text-xs font-mono text-slate-400 mt-0.5">
              Ref: {app.reference_code} • Submitted {new Date(app.created_at).toLocaleString()}
            </p>
          </div>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Newly Provisioned Store + Single-Use Activation Link Banner */}
      {approvalResult && (
        <div className="p-5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/50 space-y-3">
          <div className="flex items-center gap-2 text-emerald-800 dark:text-emerald-300 font-bold text-sm">
            <ShieldCheck className="w-5 h-5" />
            <span>Store Provisioned &amp; Activation Invitation Generated</span>
          </div>
          <p className="text-xs text-emerald-700 dark:text-emerald-200">
            Created isolated Store <strong>{approvalResult.store_name}</strong> (<code className="font-mono">{approvalResult.store_code}</code>) and Store Manager account for <strong>{approvalResult.manager_email}</strong>.
          </p>

          <div className="p-3 rounded-lg bg-white dark:bg-obsidian-900 border border-emerald-200 dark:border-emerald-800/60 space-y-2">
            <div className="flex items-center justify-between text-[11px] font-mono text-slate-500">
              <span>SINGLE-USE ACTIVATION URL (EXPIRES {new Date(approvalResult.expires_at).toLocaleString()})</span>
              <button
                type="button"
                onClick={copyActivationLink}
                className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400 font-semibold hover:underline"
              >
                {copiedUrl ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedUrl ? 'Copied' : 'Copy Link'}</span>
              </button>
            </div>
            <div className="font-mono text-xs text-slate-900 dark:text-white break-all select-all">
              {approvalResult.activation_url}
            </div>
          </div>

          {approvalResult.email_delivery && !approvalResult.email_delivery.sent && (
            <p className="text-[11px] font-mono text-amber-700 dark:text-amber-300">
              Email delivery notice: {approvalResult.email_delivery.detail} Please deliver the single-use activation link above to the verified applicant securely.
            </p>
          )}
        </div>
      )}

      {/* Business & Owner Details */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <Card title="Business Profile" subtitle="Submitted legal & location details">
          <div className="space-y-2.5 text-xs">
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Store Name</span>
              <span className="font-semibold text-slate-900 dark:text-white">{app.store_name}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Business Type</span>
              <span className="font-medium text-slate-800 dark:text-slate-200">{app.business_type}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Business Email</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{app.business_email}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Business Phone</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{app.business_phone}</span>
            </div>
            <div className="pt-1">
              <span className="text-slate-500 block mb-1">Address</span>
              <span className="text-slate-800 dark:text-slate-200">
                {app.address}, {app.city}, {app.state}, {app.country}
              </span>
            </div>
          </div>
        </Card>

        <Card title="Owner & Account Preferences" subtitle="Verified primary administrator candidate">
          <div className="space-y-2.5 text-xs">
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Owner Full Name</span>
              <span className="font-semibold text-slate-900 dark:text-white">{app.owner_full_name}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Contact Email</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{app.contact_email}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Contact Phone</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{app.contact_phone}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Preferred Username</span>
              <span className="font-mono text-indigo-600 dark:text-indigo-400">@{app.preferred_username}</span>
            </div>
            {app.additional_info && (
              <div className="pt-1">
                <span className="text-slate-500 block mb-1">Additional Information</span>
                <p className="p-2.5 rounded-lg bg-slate-50 dark:bg-obsidian-850 text-slate-700 dark:text-slate-300">
                  {app.additional_info}
                </p>
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Decision Panel */}
      {canDecide ? (
        <Card title="Platform Admin Decision" subtitle="Approve, request information, or reject this onboarding application">
          <div className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                Decision Notes / Reason / Information Request Details
              </label>
              <textarea
                rows={3}
                value={actionNotes}
                onChange={(e) => setActionNotes(e.target.value)}
                placeholder="Enter approval remarks, information requested from owner, or rejection reason..."
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <Button variant="primary" onClick={handleApprove} disabled={processing} icon={CheckCircle2}>
                Approve &amp; Provision Store
              </Button>
              {app.status === 'PENDING' && (
                <Button variant="secondary" onClick={handleMarkReview} disabled={processing} icon={Clock}>
                  Mark Under Review
                </Button>
              )}
              <Button variant="outline" onClick={handleRequestInfo} disabled={processing} icon={MessageSquarePlus}>
                Request Info
              </Button>
              <Button variant="danger" onClick={handleReject} disabled={processing} icon={XCircle}>
                Reject Application
              </Button>
            </div>
          </div>
        </Card>
      ) : (
        <Card title="Decision Recorded" subtitle={`Final status: ${app.status}`}>
          <div className="text-xs space-y-1.5">
            <div><span className="text-slate-500">Reviewed By:</span> <span className="font-semibold">{app.reviewed_by_name || 'Platform Admin'}</span></div>
            {app.reviewed_at && <div><span className="text-slate-500">Reviewed At:</span> <span className="font-mono">{new Date(app.reviewed_at).toLocaleString()}</span></div>}
            {app.approved_store_code && (
              <div><span className="text-slate-500">Provisioned Store Code:</span> <span className="font-mono font-bold text-emerald-600">{app.approved_store_code}</span></div>
            )}
            {app.review_notes && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-obsidian-850 text-slate-700 dark:text-slate-300 mt-2">
                {app.review_notes}
              </div>
            )}
          </div>
        </Card>
      )}

      {/* Audit History */}
      <Card title="Application Audit History" subtitle="Every status transition & reviewer attribution">
        <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
          {app.audit_history.map((item) => (
            <div key={item.id} className="p-3 flex items-center justify-between text-xs">
              <div>
                <span className="font-mono font-semibold text-slate-900 dark:text-white">{item.action}</span>
                <span className="text-slate-400 ml-2">by {item.actor_name}</span>
              </div>
              <span className="font-mono text-[11px] text-slate-400">
                {new Date(item.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
