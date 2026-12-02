import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowRight, CheckCircle2, KeyRound, Mail, RefreshCw } from 'lucide-react';
import api from '../../services/api';
import { Button, Badge } from '../../components/common/UIComponents';
import { StockSenseLogo } from '../../components/common/StockSenseLogo';

export const StaffVerifyEmail = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const tokenParam = searchParams.get('token') || '';

  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [verifying, setVerifying] = useState(Boolean(tokenParam));
  const [errorMsg, setErrorMsg] = useState('');
  const [verifiedResult, setVerifiedResult] = useState(null);
  const [cooldownSec, setCooldownSec] = useState(0);
  const [resending, setResending] = useState(false);
  const [infoNotice, setInfoNotice] = useState('');

  useEffect(() => {
    if (!tokenParam) return;
    const verifyByLink = async () => {
      try {
        const res = await api.post('/vacancy-applications/verify-email', { token: tokenParam });
        setVerifiedResult(res.data);
        if (res.data?.status_token) {
          sessionStorage.setItem('stocksense_staff_status_token', res.data.status_token);
        }
      } catch (err) {
        setErrorMsg(err.response?.data?.detail || 'Verification link is invalid or expired.');
      } finally {
        setVerifying(false);
      }
    };
    verifyByLink();
  }, [tokenParam]);

  useEffect(() => {
    if (cooldownSec <= 0) return;
    const t = setInterval(() => setCooldownSec((s) => (s > 1 ? s - 1 : 0)), 1000);
    return () => clearInterval(t);
  }, [cooldownSec]);

  const handleOtpSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setInfoNotice('');
    if (!email.trim() || otp.trim().length !== 6) {
      setErrorMsg('Enter your registered email address and the 6-digit OTP code.');
      return;
    }
    setVerifying(true);
    try {
      const res = await api.post('/vacancy-applications/verify-email', {
        email: email.trim().toLowerCase(),
        otp: otp.trim(),
      });
      setVerifiedResult(res.data);
      if (res.data?.status_token) {
        sessionStorage.setItem('stocksense_staff_status_token', res.data.status_token);
      }
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Invalid or expired OTP code.');
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    if (!email.trim()) {
      setErrorMsg('Enter your email address first to resend a verification code.');
      return;
    }
    setErrorMsg('');
    setResending(true);
    try {
      const res = await api.post('/vacancy-applications/resend-verification', {
        email: email.trim().toLowerCase(),
      });
      setCooldownSec(60);
      setInfoNotice(res.data?.message || 'Verification email requested.');
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Unable to resend verification code right now.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-obsidian-950 p-4 font-sans">
      <div className="w-full max-w-md bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-4 border-t-blue-500 rounded-2xl p-6 sm:p-8 shadow-card">
        <div className="mb-6">
          <StockSenseLogo to="/landing" subtitle="Email Verification" />
        </div>

        {verifying && tokenParam && !verifiedResult ? (
          <div className="py-10 text-center space-y-3">
            <div className="w-7 h-7 border-3 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto" />
            <p className="text-xs font-mono text-slate-400">Validating email verification token...</p>
          </div>
        ) : verifiedResult ? (
          <div className="text-center space-y-4">
            <div className="w-12 h-12 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25 flex items-center justify-center mx-auto">
              <CheckCircle2 className="w-6 h-6" />
            </div>
            <div>
              <Badge variant="success" size="sm">EMAIL VERIFIED</Badge>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white mt-2">
                Verification Complete
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1.5">
                {verifiedResult.message}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/80 dark:border-white/[0.08] text-xs font-mono space-y-0.5">
              <div>Reference: <strong className="text-slate-900 dark:text-white">{verifiedResult.reference_code}</strong></div>
              <div className="text-slate-500">{verifiedResult.job_title} • {verifiedResult.store_name}</div>
            </div>
            <Button
              variant="primary"
              className="w-full justify-center"
              onClick={() => navigate(`/staff/application-status?token=${encodeURIComponent(verifiedResult.status_token)}`)}
            >
              <span>View Application Timeline</span>
              <ArrowRight className="w-4 h-4 ml-1.5" />
            </Button>
          </div>
        ) : (
          <>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              Verify Your Application Email
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 mb-5">
              Only email-verified applications enter the Store Manager review queue.
            </p>

            {errorMsg && (
              <div className="mb-4 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{errorMsg}</span>
              </div>
            )}
            {infoNotice && (
              <div className="mb-4 p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 text-xs text-emerald-700 dark:text-emerald-300">
                {infoNotice}
              </div>
            )}

            <form onSubmit={handleOtpSubmit} className="space-y-4">
              <div>
                <label htmlFor="verify-email" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Application Email
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="verify-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="candidate@example.com"
                    className="w-full pl-10 pr-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl text-slate-900 dark:text-white"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="verify-otp" className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  6-Digit OTP Code
                </label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="verify-otp"
                    type="text"
                    inputMode="numeric"
                    maxLength={6}
                    required
                    value={otp}
                    onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                    placeholder="000000"
                    className="w-full pl-10 pr-3.5 py-2.5 text-center text-base font-mono tracking-[0.35em] bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl text-slate-900 dark:text-white"
                  />
                </div>
              </div>
              <Button type="submit" variant="primary" className="w-full justify-center py-2.5" loading={verifying}>
                Verify Email
              </Button>
            </form>

            <div className="mt-5 pt-4 border-t border-slate-100 dark:border-white/[0.06] flex items-center justify-between text-xs">
              <button
                type="button"
                onClick={handleResend}
                disabled={cooldownSec > 0 || resending}
                className="inline-flex items-center gap-1.5 text-blue-600 dark:text-blue-400 disabled:text-slate-400 font-medium"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${resending ? 'animate-spin' : ''}`} />
                <span>{cooldownSec > 0 ? `Wait ${cooldownSec}s` : 'Resend OTP'}</span>
              </button>
              <Link to="/staff/register" className="text-slate-500 hover:underline">
                Browse Vacancies
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
