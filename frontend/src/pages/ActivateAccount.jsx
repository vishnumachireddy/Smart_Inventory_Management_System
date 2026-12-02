import React, { useState, useEffect } from 'react';
import { useSearchParams, useNavigate } from 'react-router-dom';
import api from '../services/api';
import { Button, Badge } from '../components/common/UIComponents';
import { StockSenseLogo } from '../components/common/StockSenseLogo';
import {
  ShieldCheck,
  Lock,
  Eye,
  EyeOff,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  Store,
} from 'lucide-react';

export const ActivateAccount = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = searchParams.get('token') || '';

  const [verifying, setVerifying] = useState(true);
  const [inviteInfo, setInviteInfo] = useState(null);
  const [verifyError, setVerifyError] = useState('');

  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState('');
  const [activatedResult, setActivatedResult] = useState(null);

  useEffect(() => {
    const verify = async () => {
      if (!token || token.length < 16) {
        setVerifyError('Missing or malformed activation token.');
        setVerifying(false);
        return;
      }
      try {
        const res = await api.get(`/invitations/verify?token=${encodeURIComponent(token)}`);
        setInviteInfo(res.data);
      } catch (err) {
        setVerifyError(err.response?.data?.detail || 'This activation link is invalid, expired, or has already been used.');
      } finally {
        setVerifying(false);
      }
    };
    verify();
  }, [token]);

  const handleActivate = async (e) => {
    e.preventDefault();
    setSubmitError('');
    if (password.length < 6) {
      setSubmitError('Password must be at least 6 characters.');
      return;
    }
    if (password !== confirmPassword) {
      setSubmitError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await api.post('/invitations/activate', { token, password });
      setActivatedResult(res.data);
    } catch (err) {
      setSubmitError(err.response?.data?.detail || 'Activation failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-obsidian-950 p-4 font-sans">
      <div className="w-full max-w-md bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-4 border-t-emerald-500 rounded-2xl p-6 sm:p-8 shadow-card">
        <div className="mb-6">
          <StockSenseLogo to="/landing" subtitle="Account Activation" />
        </div>

        {verifying ? (
          <div className="py-10 text-center space-y-3">
            <div className="w-7 h-7 border-3 border-emerald-500 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-xs font-mono text-slate-400">Verifying single-use invitation token...</p>
          </div>
        ) : verifyError ? (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-start gap-2.5 text-xs text-rose-700 dark:text-rose-300">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-rose-500" />
              <div>
                <p className="font-semibold">Activation Link Unavailable</p>
                <p className="mt-1">{verifyError}</p>
              </div>
            </div>
            <Button variant="outline" className="w-full justify-center" onClick={() => navigate('/landing')}>
              Return to Homepage
            </Button>
          </div>
        ) : activatedResult ? (
          <div className="space-y-5 text-center">
            <div className="w-12 h-12 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white">Account Activated</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1.5">
                {activatedResult.message}
              </p>
            </div>
            <Button
              variant="primary"
              className="w-full justify-center"
              onClick={() => navigate(activatedResult.login_portal, { replace: true })}
            >
              <span>Proceed to Sign In</span>
              <ArrowRight className="w-3.5 h-3.5 ml-1" />
            </Button>
          </div>
        ) : (
          <>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              Set Your Account Password
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Complete single-use activation to unlock your StockSense portal.
            </p>

            {/* Verified Identity Preview */}
            <div className="my-5 p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/80 dark:border-white/[0.08] space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900 dark:text-white">{inviteInfo.full_name}</span>
                <Badge variant="primary" size="sm">
                  {String(inviteInfo.role).toUpperCase()}
                </Badge>
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                @{inviteInfo.username} • {inviteInfo.email}
              </div>
              <div className="flex items-center gap-1.5 text-[11px] text-emerald-600 dark:text-emerald-400 pt-1">
                <Store className="w-3.5 h-3.5" />
                <span>{inviteInfo.store_name}</span>
              </div>
            </div>

            {submitError && (
              <div className="mb-4 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{submitError}</span>
              </div>
            )}

            <form onSubmit={handleActivate} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  New Password (min 6 characters)
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={6}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-10 pr-10 py-2.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Confirm Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    minLength={6}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-10 pr-4 py-2.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                  />
                </div>
              </div>

              <Button type="submit" variant="primary" className="w-full justify-center py-2.5" loading={submitting}>
                <ShieldCheck className="w-4 h-4 mr-1" />
                Activate Account &amp; Save Password
              </Button>
            </form>
          </>
        )}
      </div>
    </div>
  );
};
