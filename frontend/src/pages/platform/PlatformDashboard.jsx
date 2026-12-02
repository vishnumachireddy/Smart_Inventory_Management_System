import React, { useState, useEffect } from 'react';
import {
  Store,
  Clock,
  CheckCircle2,
  XCircle,
  Users,
  ArrowRight,
  ClipboardList,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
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

export const PlatformDashboard = () => {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    api.get('/platform/dashboard', { signal: controller.signal })
      .then((res) => setData(res.data))
      .catch((err) => {
        if (err?.code !== 'ERR_CANCELED') {
          console.error('Failed to load platform dashboard:', err);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false);
        }
      });
    return () => controller.abort();
  }, []);

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-950 dark:text-white tracking-tight">
              Platform Governance &amp; Onboarding Control
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20 font-semibold">
              MULTI-TENANT ROOT
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Monitor store registrations, verify business onboarding applications, and govern active retail tenants.
          </p>
        </div>

        <Button onClick={() => navigate('/platform/applications')} icon={ClipboardList}>
          Review Applications
        </Button>
      </div>

      {/* KPI Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-indigo-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase text-slate-500">Total Stores</span>
            <Store className="w-4 h-4 text-indigo-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white">
            {loading ? '—' : data?.total_stores ?? 0}
          </div>
          <p className="text-[11px] font-mono text-slate-400 mt-1">
            {data?.active_stores ?? 0} active branches
          </p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-amber-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase text-slate-500">Pending Apps</span>
            <Clock className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white">
            {loading ? '—' : data?.pending_applications ?? 0}
          </div>
          <p className="text-[11px] font-mono text-slate-400 mt-1">
            {(data?.under_review_applications ?? 0) + (data?.info_requested_applications ?? 0)} in review / info
          </p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-emerald-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase text-slate-500">Approved</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white">
            {loading ? '—' : data?.approved_applications ?? 0}
          </div>
          <p className="text-[11px] font-mono text-slate-400 mt-1">Stores provisioned</p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-rose-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase text-slate-500">Rejected</span>
            <XCircle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white">
            {loading ? '—' : data?.rejected_applications ?? 0}
          </div>
          <p className="text-[11px] font-mono text-slate-400 mt-1">Declined submissions</p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-blue-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase text-slate-500">Active Accounts</span>
            <Users className="w-4 h-4 text-blue-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white">
            {loading ? '—' : data?.total_active_store_accounts ?? 0}
          </div>
          <p className="text-[11px] font-mono text-slate-400 mt-1">Store Admins, Managers &amp; Staff</p>
        </div>
      </div>

      {/* Recent Applications & Audit Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="Recent Onboarding Applications"
          subtitle="Latest store deployment submissions"
          headerAction={
            <Button variant="ghost" size="sm" onClick={() => navigate('/platform/applications')}>
              All Applications <ArrowRight className="w-3.5 h-3.5 ml-1" />
            </Button>
          }
        >
          <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
            {!data?.recent_applications?.length ? (
              <div className="p-6 text-center text-xs text-slate-400">No store applications submitted yet.</div>
            ) : (
              data.recent_applications.map((app) => (
                <div
                  key={app.id}
                  onClick={() => navigate(`/platform/applications/${app.id}`)}
                  className="p-3.5 flex items-center justify-between hover:bg-slate-50/70 dark:hover:bg-white/[0.02] cursor-pointer transition"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-slate-900 dark:text-white">{app.store_name}</span>
                      <span className="text-[10px] font-mono text-slate-400">{app.reference_code}</span>
                    </div>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                      {app.owner_full_name} • {app.contact_email}
                    </p>
                  </div>
                  <Badge variant={statusBadgeVariant(app.status)} size="sm">
                    {app.status}
                  </Badge>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card title="Platform Governance Audit Trail" subtitle="Latest onboarding & tenant security actions">
          <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
            {!data?.recent_audit_logs?.length ? (
              <div className="p-6 text-center text-xs text-slate-400">No audit logs available.</div>
            ) : (
              data.recent_audit_logs.map((log) => (
                <div key={log.id} className="p-3.5 flex items-start justify-between gap-3">
                  <div>
                    <div className="text-[11px] font-mono font-semibold text-slate-900 dark:text-white">
                      {log.action}
                    </div>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                      {log.actor_name} • {log.entity_type}#{log.entity_id || '—'}
                    </p>
                  </div>
                  <span className="text-[10px] font-mono text-slate-400 shrink-0">
                    {new Date(log.created_at).toLocaleString()}
                  </span>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
