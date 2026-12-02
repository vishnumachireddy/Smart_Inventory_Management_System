import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Clock,
  Mail,
  Send,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { StockSenseLogo } from '../../components/common/StockSenseLogo';

const STATUS_BADGE = {
  PENDING_EMAIL_VERIFICATION: { variant: 'warning', label: 'Awaiting Email Verification' },
  SUBMITTED: { variant: 'info', label: 'Submitted • Waiting Manager' },
  UNDER_REVIEW: { variant: 'primary', label: 'Under Review' },
  SHORTLISTED: { variant: 'purple', label: 'Shortlisted' },
  ACCEPTED: { variant: 'success', label: 'Accepted' },
  REJECTED: { variant: 'danger', label: 'Rejected' },
  WITHDRAWN: { variant: 'neutral', label: 'Withdrawn' },
};

export const StaffApplicationStatus = () => {
  const [searchParams] = useSearchParams();
  const urlToken = searchParams.get('token') || '';
  const storedToken = sessionStorage.getItem('stocksense_staff_status_token') || '';
  const activeToken = urlToken || storedToken;

  const [loading, setLoading] = useState(Boolean(activeToken));
  const [statusData, setStatusData] = useState(null);
  const [lookupError, setLookupError] = useState('');

  const [recoverEmail, setRecoverEmail] = useState('');
  const [recovering, setRecovering] = useState(false);
  const [recoverMsg, setRecoverMsg] = useState('');
  const [recoverErr, setRecoverErr] = useState('');

  useEffect(() => {
    if (!activeToken) return;
    const fetchStatus = async () => {
      setLoading(true);
      setLookupError('');
      try {
        const res = await api.get(`/vacancy-applications/status?token=${encodeURIComponent(activeToken)}`);
        setStatusData(res.data);
      } catch (err) {
        setLookupError(err.response?.data?.detail || 'Invalid or expired status token. Request a fresh link below.');
        if (!urlToken) {
          sessionStorage.removeItem('stocksense_staff_status_token');
        }
      } finally {
        setLoading(false);
      }
    };
    fetchStatus();
  }, [activeToken, urlToken]);

  const handleRecover = async (e) => {
    e.preventDefault();
    setRecoverErr('');
    setRecoverMsg('');
    if (!recoverEmail.trim()) return;
    setRecovering(true);
    try {
      const res = await api.post('/vacancy-applications/status/recover', {
        email: recoverEmail.trim().toLowerCase(),
      });
      setRecoverMsg(res.data?.message || 'If an application exists, a private status link has been emailed.');
    } catch (err) {
      setRecoverErr(err.response?.data?.detail || 'Unable to process recovery request.');
    } finally {
      setRecovering(false);
    }
  };

  const badge = statusData ? STATUS_BADGE[statusData.status] || { variant: 'neutral', label: statusData.status } : null;

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-obsidian-950 p-4 sm:p-8 font-sans">
      <div className="max-w-2xl mx-auto space-y-5">
        <div className="flex items-center justify-between">
          <StockSenseLogo to="/landing" subtitle="Application Tracker" />
          <Link
            to="/staff/login"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 hover:text-blue-600"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Staff Login</span>
          </Link>
        </div>

        {loading ? (
          <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-10 text-center">
            <div className="w-7 h-7 border-3 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
            <p className="text-xs font-mono text-slate-400">Loading private application timeline...</p>
          </div>
        ) : statusData ? (
          <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-4 border-t-blue-500 rounded-2xl p-6 sm:p-8 shadow-card space-y-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-[11px] font-mono text-slate-400 uppercase tracking-wider">
                  Reference {statusData.reference_code}
                </p>
                <h1 className="text-xl font-bold text-slate-900 dark:text-white mt-1">
                  {statusData.job_title}
                </h1>
                <p className="text-xs font-medium text-emerald-700 dark:text-emerald-400 mt-0.5">
                  {statusData.store_name}
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                  Applied {new Date(statusData.submitted_at).toLocaleString()}
                </p>
              </div>
              {badge && <Badge variant={badge.variant} size="sm">{badge.label}</Badge>}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06]">
                <div className="text-slate-400 uppercase text-[10px] font-mono">Current Stage</div>
                <div className="font-semibold text-slate-900 dark:text-white mt-1">{statusData.current_stage}</div>
              </div>
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06]">
                <div className="text-slate-400 uppercase text-[10px] font-mono">Next Step</div>
                <div className="text-slate-700 dark:text-slate-200 mt-1">{statusData.next_step}</div>
              </div>
            </div>

            {statusData.rejection_reason && (
              <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 text-xs text-rose-800 dark:text-rose-200">
                <strong>Rejection Reason:</strong> {statusData.rejection_reason}
              </div>
            )}

            <div>
              <h2 className="text-xs font-mono uppercase tracking-wider text-slate-400 mb-4">
                Recruitment &amp; Activation Timeline
              </h2>
              <div className="space-y-4">
                {(statusData.timeline || []).map((step, index) => (
                  <div key={step.key} className="flex items-start gap-3">
                    <div className="mt-0.5 shrink-0">
                      {step.failed ? (
                        <XCircle className="w-5 h-5 text-rose-500" />
                      ) : step.completed ? (
                        <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                      ) : step.active ? (
                        <Clock className="w-5 h-5 text-blue-500" />
                      ) : (
                        <div className="w-5 h-5 rounded-full border-2 border-slate-200 dark:border-white/[0.15] flex items-center justify-center text-[10px] font-mono text-slate-400">
                          {index + 1}
                        </div>
                      )}
                    </div>
                    <div className="flex-1 min-w-0 border-b border-slate-100 dark:border-white/[0.05] pb-3 last:border-b-0">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span
                          className={`text-sm font-medium ${
                            step.failed
                              ? 'text-rose-600 dark:text-rose-400'
                              : step.completed || step.active
                              ? 'text-slate-900 dark:text-white'
                              : 'text-slate-400'
                          }`}
                        >
                          {step.label}
                        </span>
                        {step.timestamp && (
                          <span className="text-[11px] font-mono text-slate-400">
                            {new Date(step.timestamp).toLocaleString()}
                          </span>
                        )}
                      </div>
                      {step.detail && (
                        <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{step.detail}</p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {statusData.status === 'PENDING_EMAIL_VERIFICATION' && (
              <div className="pt-2">
                <Link to="/staff/verify-email" className="text-xs font-semibold text-blue-600 dark:text-blue-400 hover:underline">
                  Verify email with 6-digit OTP
                </Link>
              </div>
            )}
          </div>
        ) : null}

        <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-6 sm:p-7 shadow-card space-y-4">
          <div className="flex items-start gap-2.5">
            <ShieldCheck className="w-5 h-5 text-blue-500 shrink-0 mt-0.5" />
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Recover Private Application Status Link
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Enter the email used on your vacancy application to receive a secure private status link.
              </p>
            </div>
          </div>

          {lookupError && (
            <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 text-xs text-amber-800 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{lookupError}</span>
            </div>
          )}
          {recoverErr && (
            <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{recoverErr}</span>
            </div>
          )}
          {recoverMsg && (
            <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 text-xs text-emerald-700">
              {recoverMsg}
            </div>
          )}

          <form onSubmit={handleRecover} className="flex flex-col sm:flex-row gap-2.5">
            <div className="relative flex-1">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
              <input
                type="email"
                required
                aria-label="Registered email for status recovery"
                value={recoverEmail}
                onChange={(e) => setRecoverEmail(e.target.value)}
                placeholder="Enter your application email..."
                className="w-full pl-10 pr-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
              />
            </div>
            <Button type="submit" variant="primary" loading={recovering}>
              <Send className="w-3.5 h-3.5 mr-1.5" />
              <span>Email Status Link</span>
            </Button>
          </form>

          <div className="pt-2 border-t border-slate-100 dark:border-white/[0.06] flex items-center justify-between text-xs text-slate-500">
            <Link to="/staff/register" className="text-blue-600 dark:text-blue-400 hover:underline">
              Browse open vacancies
            </Link>
            <Link to="/staff/verify-email" className="hover:underline">
              Verify email OTP
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};
