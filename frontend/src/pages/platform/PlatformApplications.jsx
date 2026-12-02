import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { Search, Eye, RefreshCw } from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';

const STATUS_TABS = [
  { id: '', label: 'All Applications' },
  { id: 'PENDING', label: 'Pending' },
  { id: 'UNDER_REVIEW', label: 'Under Review' },
  { id: 'INFORMATION_REQUESTED', label: 'Info Requested' },
  { id: 'APPROVED', label: 'Approved' },
  { id: 'REJECTED', label: 'Rejected' },
];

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

export const PlatformApplications = () => {
  const navigate = useNavigate();
  const [applications, setApplications] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);

  const loadApplications = async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (statusFilter) params.append('status', statusFilter);
      if (search.trim()) params.append('search', search.trim());
      const qs = params.toString();
      const res = await api.get(`/platform/applications${qs ? `?${qs}` : ''}`);
      setApplications(res.data || []);
    } catch (err) {
      console.error('Failed to load store applications:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApplications();
  }, [statusFilter]);

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Store Onboarding Applications
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Verify business identity, request follow-up information, or approve new isolated StockSense stores.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadApplications} icon={RefreshCw}>
          Refresh
        </Button>
      </div>

      {/* Filters */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap rounded-lg border border-slate-200/80 dark:border-white/[0.08] p-0.5 bg-slate-50 dark:bg-obsidian-900 text-xs">
          {STATUS_TABS.map((t) => (
            <button
              key={t.id || 'all'}
              onClick={() => setStatusFilter(t.id)}
              className={`px-3 py-1.5 rounded-md font-medium transition ${
                statusFilter === t.id
                  ? 'bg-white dark:bg-obsidian-800 text-slate-900 dark:text-white shadow-2xs'
                  : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadApplications();
          }}
          className="relative w-full lg:w-72"
        >
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ref, store, owner, email..."
            className="w-full pl-9 pr-3 py-1.5 rounded-lg text-xs bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
          />
        </form>
      </div>

      {/* Applications Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Reference</th>
                <th className="px-5 py-3">Store &amp; Business</th>
                <th className="px-5 py-3">Applicant &amp; Contact</th>
                <th className="px-5 py-3">Submitted</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Review</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={6} className="p-8 text-center text-slate-400">Loading applications...</td></tr>
              ) : applications.length === 0 ? (
                <tr><td colSpan={6} className="p-8 text-center text-slate-400">No applications found.</td></tr>
              ) : (
                applications.map((app) => (
                  <tr key={app.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                    <td className="px-5 py-3.5 font-mono font-semibold text-indigo-600 dark:text-indigo-400">
                      {app.reference_code}
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-900 dark:text-white">{app.store_name}</div>
                      <div className="text-[11px] text-slate-400">
                        {app.business_type} • {app.city}, {app.country}
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="font-medium text-slate-800 dark:text-slate-200">{app.owner_full_name}</div>
                      <div className="text-[11px] font-mono text-slate-400">
                        {app.contact_email} • {app.contact_phone}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 font-mono text-[11px] text-slate-500">
                      {new Date(app.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge variant={statusBadgeVariant(app.status)} size="sm">
                        {app.status}
                      </Badge>
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => navigate(`/platform/applications/${app.id}`)}
                        icon={Eye}
                      >
                        Inspect
                      </Button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
