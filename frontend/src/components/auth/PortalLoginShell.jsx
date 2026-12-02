import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { Button } from '../common/UIComponents';
import { StockSenseLogo } from '../common/StockSenseLogo';
import {
  Lock,
  Mail,
  AlertCircle,
  ArrowRight,
  Eye,
  EyeOff,
  HelpCircle,
  CheckCircle2,
} from 'lucide-react';

export const PortalLoginShell = ({
  portalTitle,
  portalSubtitle,
  portalBadge,
  endpoint,
  redirectPath,
  accentGradient,
  accentBadgeClass,
  accentBorderClass,
  icon: PortalIcon,
  capabilities = [],
  forgotPasswordHelp,
  footerLink,
  portalActions,
}) => {
  const { loginPortal } = useAuth();
  const navigate = useNavigate();
  const [emailOrUsername, setEmailOrUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [rememberMe, setRememberMe] = useState(true);
  const [showForgotHelp, setShowForgotHelp] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!emailOrUsername.trim() || !password) {
      setError('Please enter both your email/username and password.');
      return;
    }

    setLoading(true);
    try {
      await loginPortal(emailOrUsername.trim(), password, endpoint, rememberMe);
      navigate(redirectPath, { replace: true });
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(detail || 'Authentication failed. Please check your credentials and portal authorization.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-obsidian-950 font-sans">
      {/* Left Branded Portal Showcase (Desktop) */}
      <div className="hidden lg:flex lg:w-[44%] bg-obsidian-900 border-r border-white/[0.08] p-10 flex-col justify-between relative overflow-hidden">
        <div className="absolute inset-0 bg-grid-pattern opacity-25 pointer-events-none" />
        <div className={`absolute -top-24 -left-24 w-96 h-96 rounded-full blur-3xl opacity-20 ${accentGradient}`} />

        <div className="relative z-10">
          <div className="mb-10">
            <StockSenseLogo
              to="/landing"
              subtitle="Autonomous Retail Intelligence"
              size="lg"
              darkText={true}
            />
          </div>

          <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-mono font-semibold uppercase tracking-wider border mb-5 ${accentBadgeClass}`}>
            <PortalIcon className="w-3.5 h-3.5" />
            {portalBadge}
          </span>

          <h2 className="text-3xl font-bold text-white tracking-tight leading-snug">
            {portalTitle}
          </h2>
          <p className="text-sm text-slate-400 mt-3 leading-relaxed max-w-md">
            {portalSubtitle}
          </p>

          <div className="mt-8 space-y-3">
            {capabilities.map((cap, idx) => (
              <div key={idx} className="flex items-start gap-2.5 text-xs text-slate-300">
                <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>{cap}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="relative z-10 pt-6 border-t border-white/[0.08] flex items-center justify-between text-[11px] font-mono text-slate-500">
          <span>STRICT ROLE-ISOLATED GATEWAY</span>
          <span>STORE-SCOPED TLS</span>
        </div>
      </div>

      {/* Right Authentication Form */}
      <div className="flex-1 flex items-center justify-center p-5 sm:p-8">
        <div className={`w-full max-w-md bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] ${accentBorderClass} rounded-2xl p-6 sm:p-8 shadow-card`}>
          {/* Mobile Header Branding */}
          <div className="lg:hidden mb-5">
            <StockSenseLogo to="/landing" />
          </div>

          <div className="mb-6">
            <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[10px] font-mono font-semibold uppercase tracking-wider border mb-3 ${accentBadgeClass}`}>
              <PortalIcon className="w-3 h-3" />
              {portalBadge}
            </span>
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              {portalTitle}
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
              Sign in with your authorized credentials to continue.
            </p>
          </div>

          {error && (
            <div className="mb-5 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-start gap-2.5 text-xs text-rose-700 dark:text-rose-300 font-medium">
              <AlertCircle className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1.5">
                Email Address or Username
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  required
                  autoComplete="username"
                  value={emailOrUsername}
                  onChange={(e) => setEmailOrUsername(e.target.value)}
                  placeholder="name@stocksense.com"
                  className="w-full pl-10 pr-4 py-2.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] focus:border-slate-400 dark:focus:border-white/[0.2] focus:bg-white dark:focus:bg-obsidian-900 focus:outline-none transition text-slate-900 dark:text-white"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Password
                </label>
                <button
                  type="button"
                  onClick={() => setShowForgotHelp((prev) => !prev)}
                  className="text-[11px] font-medium text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200 transition"
                >
                  Forgot password?
                </button>
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type={showPassword ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full pl-10 pr-10 py-2.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] focus:border-slate-400 dark:focus:border-white/[0.2] focus:bg-white dark:focus:bg-obsidian-900 focus:outline-none transition text-slate-900 dark:text-white"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 transition"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            {showForgotHelp && (
              <div className="p-3 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/80 dark:border-white/[0.08] text-[11px] text-slate-600 dark:text-slate-300 flex items-start gap-2">
                <HelpCircle className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
                <span>{forgotPasswordHelp}</span>
              </div>
            )}

            <div className="flex items-center justify-between">
              <label className="flex items-center gap-2 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                  className="rounded border-slate-300 dark:border-slate-600 text-emerald-600 focus:ring-emerald-500"
                />
                <span className="text-xs text-slate-600 dark:text-slate-400">
                  Keep me signed in on this device
                </span>
              </label>
            </div>

            <Button type="submit" variant="primary" className="w-full justify-center py-2.5" loading={loading}>
              {!loading && (
                <>
                  <span>Sign In</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </>
              )}
            </Button>
          </form>

          {portalActions && <div className="mt-6 pt-5 border-t border-slate-100 dark:border-white/[0.06]">{portalActions}</div>}

          {footerLink && (
            <div className="mt-5 text-center text-xs text-slate-500 dark:text-slate-400">
              {footerLink.text}{' '}
              <Link to={footerLink.to} className="font-medium text-emerald-600 dark:text-emerald-400 hover:underline">
                {footerLink.linkLabel}
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
