import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import api from '../services/api';
import { Button, Badge } from '../components/common/UIComponents';
import { StockSenseLogo } from '../components/common/StockSenseLogo';
import {
  Building2,
  User,
  CheckCircle2,
  AlertCircle,
  ArrowRight,
  Clock,
  ShieldCheck,
  Mail,
} from 'lucide-react';

const BUSINESS_TYPES = [
  'Supermarket / Hypermarket',
  'Grocery & Fresh Produce',
  'Pharmacy & Wellness',
  'Convenience & Minimart',
  'Specialty Food & Beverage',
  'Wholesale & Cash-and-Carry',
];

export const Register = () => {
  const [formData, setFormData] = useState({
    store_name: '',
    business_type: BUSINESS_TYPES[0],
    address: '',
    city: '',
    state: '',
    country: 'United States',
    business_email: '',
    business_phone: '',
    owner_full_name: '',
    contact_email: '',
    contact_phone: '',
    preferred_username: '',
    additional_info: '',
  });

  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [submittedApp, setSubmittedApp] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.post('/onboarding/apply', formData);
      setSubmittedApp(res.data);
    } catch (err) {
      const detail = err.response?.data?.detail;
      if (Array.isArray(detail)) {
        setError(detail.map((d) => d.msg).join(' • '));
      } else {
        setError(detail || 'Unable to submit store onboarding application. Please verify all fields.');
      }
    } finally {
      setLoading(false);
    }
  };

  if (submittedApp) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-obsidian-950 p-4 font-sans">
        <div className="w-full max-w-lg bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-8 shadow-card">
          <div className="w-12 h-12 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 flex items-center justify-center mb-5">
            <CheckCircle2 className="w-6 h-6" />
          </div>

          <div className="flex items-center gap-2 mb-2">
            <Badge variant="warning" size="sm">{submittedApp.status}</Badge>
            <span className="text-xs font-mono text-slate-400">ONBOARDING APPLICATION</span>
          </div>

          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Application Submitted for Review
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1.5 leading-relaxed">
            Thank you. Your onboarding request for <strong className="text-slate-800 dark:text-slate-200">{submittedApp.store_name}</strong> has been queued for verification by a StockSense Platform Administrator.
          </p>

          <div className="mt-6 p-4 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/80 dark:border-white/[0.08] space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-mono">Application Reference</span>
              <span className="font-mono font-bold text-sm text-emerald-600 dark:text-emerald-400 select-all">
                {submittedApp.reference_code}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-mono">Current Status</span>
              <span className="font-mono font-semibold text-amber-600 dark:text-amber-400">
                {submittedApp.status}
              </span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-500 font-mono">Submitted At</span>
              <span className="font-mono text-slate-700 dark:text-slate-300">
                {new Date(submittedApp.submitted_at).toLocaleString()}
              </span>
            </div>
          </div>

          <div className="mt-4 p-3.5 rounded-xl bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200/60 dark:border-blue-800/40 text-[11px] text-blue-800 dark:text-blue-200 flex items-start gap-2.5">
            <Clock className="w-4 h-4 shrink-0 mt-0.5 text-blue-500" />
            <div className="space-y-1">
              <p className="font-semibold">What happens next?</p>
              <p>
                No store or manager session is created until Platform Admin approval. Once approved, a single-use account activation link will be issued so you can set your Store Manager password securely.
              </p>
              {submittedApp.email_delivery && !submittedApp.email_delivery.sent && (
                <p className="text-amber-700 dark:text-amber-300 font-mono pt-1">
                  Note: {submittedApp.email_delivery.detail} Please save your reference code ({submittedApp.reference_code}).
                </p>
              )}
            </div>
          </div>

          <div className="mt-6 flex items-center justify-between">
            <Link to="/landing">
              <Button variant="outline" size="sm">Back to Homepage</Button>
            </Link>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setSubmittedApp(null)}
            >
              Submit Another Application
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-obsidian-950 py-10 px-4 font-sans">
      <div className="w-full max-w-2xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-6 sm:p-8 shadow-card">
        <div className="mb-6 pb-4 border-b border-slate-100 dark:border-white/[0.06]">
          <div className="flex items-center justify-between mb-3">
            <StockSenseLogo to="/landing" />
            <span className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-700 dark:text-amber-300 border border-amber-500/20">
              <ShieldCheck className="w-3 h-3" /> PLATFORM ADMIN REVIEW REQUIRED
            </span>
          </div>

          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Store Onboarding Application
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Apply to onboard your retail store onto StockSense. Approved applications receive a private, isolated store workspace and a secure activation invitation.
          </p>
        </div>

        {error && (
          <div className="mb-5 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-start gap-2.5 text-xs text-rose-700 dark:text-rose-300 font-medium">
            <AlertCircle className="w-4 h-4 shrink-0 text-rose-600 dark:text-rose-400 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* Business Details */}
          <div className="space-y-3.5">
            <div className="flex items-center gap-2 text-xs font-mono font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <Building2 className="w-3.5 h-3.5 text-emerald-500" />
              <span>1. Business Details</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Retail Store / Supermarket Name *
                </label>
                <input
                  type="text"
                  required
                  value={formData.store_name}
                  onChange={(e) => setFormData({ ...formData, store_name: e.target.value })}
                  placeholder="Evergreen Fresh Market"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Business Type *
                </label>
                <select
                  value={formData.business_type}
                  onChange={(e) => setFormData({ ...formData, business_type: e.target.value })}
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                >
                  {BUSINESS_TYPES.map((bt) => (
                    <option key={bt} value={bt}>{bt}</option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Business Street Address *
              </label>
              <input
                type="text"
                required
                value={formData.address}
                onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                placeholder="450 Market Street, Suite 12"
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">City *</label>
                <input
                  type="text"
                  required
                  value={formData.city}
                  onChange={(e) => setFormData({ ...formData, city: e.target.value })}
                  placeholder="Austin"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">State / Province *</label>
                <input
                  type="text"
                  required
                  value={formData.state}
                  onChange={(e) => setFormData({ ...formData, state: e.target.value })}
                  placeholder="TX"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Country *</label>
                <input
                  type="text"
                  required
                  value={formData.country}
                  onChange={(e) => setFormData({ ...formData, country: e.target.value })}
                  placeholder="United States"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Business Email *
                </label>
                <input
                  type="email"
                  required
                  value={formData.business_email}
                  onChange={(e) => setFormData({ ...formData, business_email: e.target.value })}
                  placeholder="ops@evergreenmarket.com"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Business Phone Number *
                </label>
                <input
                  type="tel"
                  required
                  value={formData.business_phone}
                  onChange={(e) => setFormData({ ...formData, business_phone: e.target.value })}
                  placeholder="+1 (512) 555-0140"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
            </div>
          </div>

          {/* Owner & Account Preferences */}
          <div className="space-y-3.5 pt-4 border-t border-slate-100 dark:border-white/[0.06]">
            <div className="flex items-center gap-2 text-xs font-mono font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <User className="w-3.5 h-3.5 text-blue-500" />
              <span>2. Owner Contact &amp; Account Preferences</span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Owner Full Name *
                </label>
                <input
                  type="text"
                  required
                  value={formData.owner_full_name}
                  onChange={(e) => setFormData({ ...formData, owner_full_name: e.target.value })}
                  placeholder="Elena Rostova"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Preferred Username *
                </label>
                <input
                  type="text"
                  required
                  minLength={3}
                  pattern="[a-zA-Z0-9._-]+"
                  value={formData.preferred_username}
                  onChange={(e) => setFormData({ ...formData, preferred_username: e.target.value })}
                  placeholder="elena_evergreen"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Owner Contact Email *
                </label>
                <input
                  type="email"
                  required
                  value={formData.contact_email}
                  onChange={(e) => setFormData({ ...formData, contact_email: e.target.value })}
                  placeholder="elena@evergreenmarket.com"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                  Owner Contact Phone *
                </label>
                <input
                  type="tel"
                  required
                  value={formData.contact_phone}
                  onChange={(e) => setFormData({ ...formData, contact_phone: e.target.value })}
                  placeholder="+1 (512) 555-0199"
                  className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">
                Additional Information / Verification Notes
              </label>
              <textarea
                rows={3}
                value={formData.additional_info}
                onChange={(e) => setFormData({ ...formData, additional_info: e.target.value })}
                placeholder="Store count, approximate SKU volume, POS register count, or business registration details..."
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>
          </div>

          <Button type="submit" loading={loading} className="w-full py-2.5 text-xs font-semibold">
            Submit Store Onboarding Application
            <ArrowRight className="w-3.5 h-3.5 ml-1" />
          </Button>
        </form>

        <p className="text-center text-xs text-slate-500 dark:text-slate-400 mt-5">
          <Link to="/landing" className="hover:text-slate-900 dark:hover:text-white hover:underline">
            ← Return to Homepage
          </Link>
        </p>
      </div>
    </div>
  );
};
