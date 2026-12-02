import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  Store,
  Users,
  Package,
  ShoppingBag,
  Layers,
  AlertTriangle,
  RefreshCw,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button, Card } from '../../components/common/UIComponents';

export const PlatformStoreDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  const loadStoreDetail = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const res = await api.get(`/platform/stores/${id}`);
      setData(res.data);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load store details.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadStoreDetail();
  }, [id]);

  const handleToggleStoreStatus = async () => {
    if (!data?.store) return;
    try {
      await api.put(`/platform/stores/${data.store.id}/status?is_active=${!data.store.is_active}`);
      loadStoreDetail();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to update store status.');
    }
  };

  if (loading) {
    return <div className="py-12 text-center text-xs font-mono text-slate-400">Loading store operational details...</div>;
  }

  if (!data?.store) {
    return (
      <div className="space-y-4">
        <Button variant="ghost" size="sm" onClick={() => navigate('/platform/stores')} icon={ArrowLeft}>
          Back to Stores
        </Button>
        <div className="p-6 rounded-xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/60 text-xs text-rose-700 dark:text-rose-300">
          {errorMsg || 'Store not found.'}
        </div>
      </div>
    );
  }

  const { store, overview, managers, staff, recent_audit_logs, application_reference } = data;

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <button
            type="button"
            onClick={() => navigate('/platform/stores')}
            className="flex items-center gap-1 text-xs font-mono text-slate-400 hover:text-indigo-500 mb-2"
          >
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Registered Stores
          </button>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              {store.name}
            </h1>
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20 font-semibold">
              {store.code}
            </span>
            <Badge variant={store.is_active ? 'success' : 'danger'} size="sm">
              {store.is_active ? 'ACTIVE' : 'SUSPENDED'}
            </Badge>
            {application_reference && (
              <span className="text-[11px] font-mono text-slate-400">Ref: {application_reference}</span>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={loadStoreDetail} icon={RefreshCw}>
            Refresh
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => navigate(`/platform/users?store_id=${store.id}`)}
            icon={Users}
          >
            Manage Accounts
          </Button>
          <Button
            variant={store.is_active ? 'danger' : 'primary'}
            size="sm"
            onClick={handleToggleStoreStatus}
          >
            {store.is_active ? 'Suspend Store' : 'Activate Store'}
          </Button>
        </div>
      </div>

      {/* Store Profile & Operational Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card title="Store Profile" subtitle="Registered business configuration">
          <div className="space-y-2 text-xs">
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Email</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{store.email || '—'}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Phone</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">{store.phone || '—'}</span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Currency &amp; Tax</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">
                {store.currency} • {(Number(store.tax_rate) * 100).toFixed(1)}%
              </span>
            </div>
            <div className="flex justify-between py-1 border-b border-slate-100 dark:border-white/[0.04]">
              <span className="text-slate-500">Created</span>
              <span className="font-mono text-slate-800 dark:text-slate-200">
                {new Date(store.created_at).toLocaleDateString()}
              </span>
            </div>
            <div className="pt-1">
              <span className="text-slate-500 block mb-1">Address</span>
              <span className="text-slate-800 dark:text-slate-200">{store.address || '—'}</span>
            </div>
          </div>
        </Card>

        <div className="lg:col-span-2 grid grid-cols-2 sm:grid-cols-3 gap-4">
          <div className="p-4 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
            <div className="flex items-center justify-between text-slate-400 text-[10px] font-mono uppercase">
              <span>Team Accounts</span>
              <Users className="w-4 h-4 text-indigo-500" />
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-2">
              {overview.total_accounts}
            </div>
            <div className="text-[11px] font-mono text-slate-400 mt-1">
              {overview.managers_count} Manager • {overview.staff_count} Staff
            </div>
          </div>

          <div className="p-4 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
            <div className="flex items-center justify-between text-slate-400 text-[10px] font-mono uppercase">
              <span>Catalog SKUs</span>
              <Package className="w-4 h-4 text-emerald-500" />
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-2">
              {overview.total_products}
            </div>
            <div className="text-[11px] font-mono text-slate-400 mt-1">
              {overview.total_batches} stock batches
            </div>
          </div>

          <div className="p-4 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
            <div className="flex items-center justify-between text-slate-400 text-[10px] font-mono uppercase">
              <span>Low Stock Alerts</span>
              <AlertTriangle className="w-4 h-4 text-amber-500" />
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-2">
              {overview.low_stock_products}
            </div>
            <div className="text-[11px] font-mono text-slate-400 mt-1">
              {overview.total_suppliers} active suppliers
            </div>
          </div>

          <div className="p-4 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
            <div className="flex items-center justify-between text-slate-400 text-[10px] font-mono uppercase">
              <span>Completed Sales</span>
              <ShoppingBag className="w-4 h-4 text-blue-500" />
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-2">
              {overview.total_sales}
            </div>
            <div className="text-[11px] font-mono text-slate-400 mt-1">
              {store.currency} {Number(overview.total_revenue || 0).toFixed(2)} revenue
            </div>
          </div>

          <div className="p-4 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
            <div className="flex items-center justify-between text-slate-400 text-[10px] font-mono uppercase">
              <span>Purchase Orders</span>
              <Layers className="w-4 h-4 text-purple-500" />
            </div>
            <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white mt-2">
              {overview.total_purchases}
            </div>
            <div className="text-[11px] font-mono text-slate-400 mt-1">Procurement ledger</div>
          </div>

          <div className="p-4 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]">
            <div className="flex items-center justify-between text-slate-400 text-[10px] font-mono uppercase">
              <span>Isolation Scope</span>
              <Store className="w-4 h-4 text-emerald-500" />
            </div>
            <div className="text-sm font-bold font-mono text-emerald-600 dark:text-emerald-400 mt-3">
              TENANT #{store.id}
            </div>
            <div className="text-[11px] font-mono text-slate-400 mt-1">Strictly partitioned</div>
          </div>
        </div>
      </div>

      {/* Assigned Managers & Staff */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Assigned Managers" subtitle={`${managers.length} Manager account(s)`}>
          {managers.length === 0 ? (
            <div className="py-6 text-center text-xs text-slate-400">No Managers assigned to this store.</div>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {managers.map((m) => (
                <div key={m.id} className="py-3 flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold text-slate-900 dark:text-white">{m.full_name}</div>
                    <div className="text-[11px] font-mono text-slate-400">@{m.username} • {m.email}</div>
                  </div>
                  <Badge
                    variant={m.requires_password_setup ? 'warning' : m.is_active ? 'success' : 'danger'}
                    size="sm"
                  >
                    {m.requires_password_setup ? 'PENDING ACTIVATION' : m.is_active ? 'ACTIVE' : 'DEACTIVATED'}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card title="Assigned Staff" subtitle={`${staff.length} Staff account(s)`}>
          {staff.length === 0 ? (
            <div className="py-6 text-center text-xs text-slate-400">No Staff assigned to this store.</div>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {staff.map((st) => (
                <div key={st.id} className="py-3 flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold text-slate-900 dark:text-white">{st.full_name}</div>
                    <div className="text-[11px] font-mono text-slate-400">@{st.username} • {st.email}</div>
                  </div>
                  <Badge
                    variant={st.requires_password_setup ? 'warning' : st.is_active ? 'success' : 'danger'}
                    size="sm"
                  >
                    {st.requires_password_setup ? 'PENDING ACTIVATION' : st.is_active ? 'ACTIVE' : 'DEACTIVATED'}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Store Audit Trail */}
      <Card title="Store Audit Log" subtitle="Recent store-scoped security & operational events">
        {recent_audit_logs.length === 0 ? (
          <div className="py-6 text-center text-xs text-slate-400">No audit logs recorded for this store yet.</div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
            {recent_audit_logs.map((log) => (
              <div key={log.id} className="py-2.5 flex items-center justify-between gap-4 text-xs">
                <div>
                  <span className="font-mono font-semibold text-slate-900 dark:text-white">{log.action}</span>
                  <span className="text-slate-400 ml-2">by {log.actor_name}</span>
                </div>
                <span className="font-mono text-[11px] text-slate-400 shrink-0">
                  {new Date(log.created_at).toLocaleString()}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
};
