import React, { useState, useEffect } from 'react';
import {
  ShoppingCart,
  Search,
  Boxes,
  AlertTriangle,
  Clock,
  Receipt,
  CheckCircle2,
  ArrowRight,
  Package,
} from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import api from '../../services/api';
import { Card, Badge, Button } from '../../components/common/UIComponents';
import { useAuth } from '../../context/AuthContext';

export const StaffDashboard = () => {
  const { user, currentStore } = useAuth();
  const navigate = useNavigate();
  const [summary, setSummary] = useState(null);
  const [recentSales, setRecentSales] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const loadStaffHome = async () => {
      setLoading(true);
      try {
        const [sumRes, salesRes, notifRes] = await Promise.allSettled([
          api.get('/dashboard/staff-summary'),
          api.get('/sales?limit=6'),
          api.get('/notifications?unread_only=true&limit=5'),
        ]);
        if (sumRes.status === 'fulfilled') setSummary(sumRes.value.data);
        if (salesRes.status === 'fulfilled') setRecentSales(salesRes.value.data || []);
        if (notifRes.status === 'fulfilled') setAlerts(notifRes.value.data || []);
      } finally {
        setLoading(false);
      }
    };
    loadStaffHome();
  }, []);

  return (
    <div className="space-y-6 font-sans">
      {/* Shift Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-950 dark:text-white tracking-tight">
              Retail Floor & POS Shift Console
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20 font-semibold">
              ACTIVE SHIFT
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Welcome back, <span className="font-semibold text-slate-700 dark:text-slate-200">{user?.full_name}</span> • Assigned to{' '}
            <span className="font-mono">{currentStore?.name || 'Store'}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => navigate('/staff/products')} icon={Search}>
            Barcode Lookup
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate('/staff/pos')} icon={ShoppingCart}>
            Open POS Checkout
          </Button>
        </div>
      </div>

      {/* Shift Operational Metrics */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-blue-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-500">My Checkouts Today</span>
            <Receipt className="w-4 h-4 text-blue-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white tabular-nums">
            {loading ? '—' : summary?.my_sales_today_count ?? 0}
          </div>
          <p className="text-[11px] text-slate-400 mt-1 font-mono">
            Store total today: {summary?.store_sales_today_count ?? 0} receipts
          </p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-emerald-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-500">Active Floor SKUs</span>
            <Package className="w-4 h-4 text-emerald-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white tabular-nums">
            {loading ? '—' : summary?.active_products_count ?? 0}
          </div>
          <p className="text-[11px] text-slate-400 mt-1 font-mono">Ready for barcode scan</p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-amber-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-500">Low / Out Stock</span>
            <AlertTriangle className="w-4 h-4 text-amber-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white tabular-nums">
            {loading ? '—' : (summary?.low_stock_count ?? 0) + (summary?.out_of_stock_count ?? 0)}
          </div>
          <p className="text-[11px] text-slate-400 mt-1 font-mono">
            {summary?.out_of_stock_count ?? 0} out of stock on shelves
          </p>
        </div>

        <div className="p-4 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-rose-500 rounded-xl shadow-subtle">
          <div className="flex items-center justify-between mb-2">
            <span className="text-[11px] font-mono uppercase tracking-wider text-slate-500">Expiring (&lt;30d)</span>
            <Clock className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-2xl font-bold font-mono text-slate-900 dark:text-white tabular-nums">
            {loading ? '—' : summary?.expiring_soon_count ?? 0}
          </div>
          <p className="text-[11px] text-slate-400 mt-1 font-mono">Batches requiring FEFO rotation</p>
        </div>
      </div>

      {/* Quick Operations Shortcuts */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <button
          onClick={() => navigate('/staff/pos')}
          className="text-left p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] hover:border-blue-500/50 rounded-xl shadow-subtle transition group"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="p-2 rounded-lg bg-blue-500/10 text-blue-600 dark:text-blue-400">
              <ShoppingCart className="w-5 h-5" />
            </div>
            <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-blue-500 transition" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Launch POS Checkout</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Process customer orders, scan barcodes, and generate receipts.
          </p>
        </button>

        <button
          onClick={() => navigate('/staff/products')}
          className="text-left p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] hover:border-emerald-500/50 rounded-xl shadow-subtle transition group"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400">
              <Search className="w-5 h-5" />
            </div>
            <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-emerald-500 transition" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Product & Barcode Lookup</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Verify item prices, SKU codes, and live shelf quantities.
          </p>
        </button>

        <button
          onClick={() => navigate('/staff/inventory')}
          className="text-left p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] hover:border-cyan-500/50 rounded-xl shadow-subtle transition group"
        >
          <div className="flex items-center justify-between mb-2">
            <div className="p-2 rounded-lg bg-cyan-500/10 text-cyan-600 dark:text-cyan-400">
              <Boxes className="w-5 h-5" />
            </div>
            <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-cyan-500 transition" />
          </div>
          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">Check Stock Availability</h3>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Inspect available units and near-expiry shelf batches.
          </p>
        </button>
      </div>

      {/* Bottom Grid: Recent Receipts & Inventory Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title="Recent Sales Transactions"
          subtitle="Latest customer receipts recorded at POS"
          headerAction={
            <Button variant="ghost" size="sm" onClick={() => navigate('/staff/sales')}>
              View All
            </Button>
          }
        >
          <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
            {recentSales.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-400">No recent sales recorded yet.</div>
            ) : (
              recentSales.map((s) => (
                <div key={s.id} className="p-3.5 flex items-center justify-between hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <div>
                    <div className="text-xs font-semibold font-mono text-slate-900 dark:text-white">
                      {s.invoice_number}
                    </div>
                    <div className="text-[11px] text-slate-400">
                      {s.customer_name || 'Walk-in Customer'} • {s.items?.length || 0} items
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-xs font-bold font-mono text-slate-900 dark:text-white">
                      ${Number(s.total_amount || 0).toFixed(2)}
                    </div>
                    <Badge variant="success" size="sm">{s.payment_method?.toUpperCase() || 'PAID'}</Badge>
                  </div>
                </div>
              ))
            )}
          </div>
        </Card>

        <Card
          title="Active Floor Alerts"
          subtitle="Stockouts and near-expiry items needing attention"
          headerAction={
            <Button variant="ghost" size="sm" onClick={() => navigate('/staff/notifications')}>
              All Alerts
            </Button>
          }
        >
          <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
            {alerts.length === 0 ? (
              <div className="p-6 text-center text-xs text-slate-400 flex flex-col items-center gap-2">
                <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                <span>All floor inventory thresholds look healthy.</span>
              </div>
            ) : (
              alerts.map((a) => (
                <div key={a.id} className="p-3.5 flex items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold text-slate-900 dark:text-white">{a.title}</p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">{a.message}</p>
                  </div>
                  <Badge variant={a.priority === 'critical' ? 'danger' : 'warning'} size="sm">
                    {a.priority?.toUpperCase() || 'ALERT'}
                  </Badge>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
};
