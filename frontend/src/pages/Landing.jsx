import React from 'react';
import { Link } from 'react-router-dom';
import {
  Boxes,
  TrendingUp,
  ShieldCheck,
  Layers,
  ArrowRight,
  Receipt,
  Clock,
  Sparkles,
  CheckCircle2,
  Store,
  BarChart3,
  Cpu,
  ChevronRight,
  LogOut,
  LayoutDashboard,
} from 'lucide-react';
import { Button, Badge } from '../components/common/UIComponents';
import { StockSenseLogo } from '../components/common/StockSenseLogo';
import { useAuth } from '../context/AuthContext';
import { getPortalDashboard, getPortalPrefix, getUserRole } from '../utils/portal';

export const Landing = () => {
  const { isAuthenticated, user, logout } = useAuth();
  const role = getUserRole(user);
  const dashboardPath = getPortalDashboard(role);
  const portalPrefix = getPortalPrefix(role);
  const portalLabel =
    role === 'platform_admin'
      ? 'Platform Dashboard'
      : role === 'manager'
      ? 'Manager Dashboard'
      : 'Staff Dashboard';
  const capabilities = [
    {
      icon: Clock,
      title: 'FEFO Batch Ledger',
      description:
        'First-Expired, First-Out allocation with sub-day shelf-life auditing. Eliminates shrinkage and spoiled stock before it touches the sales floor.',
      tag: 'FINANCIAL ACCURACY',
    },
    {
      icon: TrendingUp,
      title: 'Predictive Demand Signals',
      description:
        'Continuous algorithmic trend modeling across seasonality, velocity anomalies, and stock burn rates to prevent stockouts.',
      tag: 'AUTONOMOUS REORDER',
    },
    {
      icon: Layers,
      title: 'Vendor Procurement Engine',
      description:
        'End-to-end purchase order generation, preferred supplier routing, minimum order quantity enforcement, and automated stock intake.',
      tag: 'MULTI-SUPPLIER',
    },
    {
      icon: Receipt,
      title: 'High-Velocity POS Terminal',
      description:
        'Sub-second barcode scanning, multi-tier tax computations, receipt tape generation, and immediate batch deduction at the counter.',
      tag: '<120MS CHECKOUT',
    },
  ];

  const telemetryMetrics = [
    { label: 'Inventory Valuation Monitored', value: '$2.4M+', detail: 'across multi-store scopes' },
    { label: 'Stock Shrinkage Reduction', value: '38.4%', detail: 'via automated FEFO allocation' },
    { label: 'Checkout Transaction Latency', value: '84ms', detail: 'p99 cashier response' },
    { label: 'Supplier Lead Time Prediction', value: '99.2%', detail: 'delivery precision' },
  ];

  return (
    <div className="min-h-screen bg-white dark:bg-obsidian-950 text-slate-900 dark:text-slate-100 font-sans selection:bg-emerald-500/20 selection:text-emerald-400">
      {/* Top Header */}
      <header className="border-b border-slate-200/80 dark:border-white/[0.08] sticky top-0 bg-white/80 dark:bg-obsidian-950/80 backdrop-blur-md z-30">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <StockSenseLogo to="/landing" subtitle="Retail Intelligence" version="" />

          <div className="flex items-center gap-3">
            {isAuthenticated ? (
              <>
                <Badge
                  variant={role === 'platform_admin' ? 'purple' : role === 'manager' ? 'primary' : 'info'}
                  size="sm"
                >
                  {String(role || 'user').toUpperCase()}
                </Badge>
                <span className="hidden sm:inline text-xs font-medium text-slate-700 dark:text-slate-300">
                  {user?.full_name}
                </span>
                <Link to={dashboardPath}>
                  <Button size="sm" variant="primary" icon={LayoutDashboard}>
                    Open Dashboard
                  </Button>
                </Link>
                <Button size="sm" variant="ghost" onClick={logout} icon={LogOut}>
                  Sign Out
                </Button>
              </>
            ) : (
              <>
                <Link
                  to="/staff/login"
                  className="text-xs font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white px-3 py-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-white/[0.06] transition"
                >
                  Staff Login
                </Link>
                <Link to="/register">
                  <Button size="sm" variant="primary">
                    Deploy Store
                    <ArrowRight className="w-3.5 h-3.5 ml-1" />
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative pt-20 pb-16 px-6 border-b border-slate-100 dark:border-white/[0.06] overflow-hidden">
        {/* Subtle architectural background grid */}
        <div className="absolute inset-0 bg-grid-pattern opacity-60 pointer-events-none" />

        <div className="max-w-5xl mx-auto text-center relative z-10">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-slate-200/80 dark:border-white/[0.1] bg-slate-50 dark:bg-obsidian-900 text-[11px] font-mono text-slate-600 dark:text-slate-400 mb-6">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500" />
            StockSense v2.4 Enterprise Release
          </div>

          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-slate-950 dark:text-white leading-[1.1] max-w-4xl mx-auto">
            Autonomous Retail Inventory Intelligence
          </h1>

          <p className="mt-6 text-base sm:text-lg text-slate-600 dark:text-slate-400 max-w-2xl mx-auto font-normal leading-relaxed">
            Eliminate stockouts, automate supplier replenishment, and audit every batch with first-expired
            ledger precision. Built for modern retail enterprises and high-volume supermarkets.
          </p>

          <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
            {isAuthenticated ? (
              <>
                <Link to={dashboardPath}>
                  <Button size="lg" variant="primary" className="w-full sm:w-auto">
                    Return to {portalLabel}
                    <ArrowRight className="w-4 h-4 ml-1.5" />
                  </Button>
                </Link>
                <Link to={`${portalPrefix}/ai-assistant`}>
                  <Button size="lg" variant="secondary" className="w-full sm:w-auto" icon={Sparkles}>
                    Open AI Copilot
                  </Button>
                </Link>
              </>
            ) : (
              <>
                <Link to="/staff/login">
                  <Button size="lg" variant="primary" className="w-full sm:w-auto">
                    Staff Login
                    <ArrowRight className="w-4 h-4 ml-1.5" />
                  </Button>
                </Link>
                <Link to="/register">
                  <Button size="lg" variant="secondary" className="w-full sm:w-auto">
                    Onboard New Store
                  </Button>
                </Link>
              </>
            )}
          </div>

          {/* Telemetry Strip */}
          <div className="mt-16 pt-10 border-t border-slate-200/60 dark:border-white/[0.06] grid grid-cols-2 md:grid-cols-4 gap-6 text-left">
            {telemetryMetrics.map((m, i) => (
              <div key={i} className="p-3">
                <div className="text-2xl sm:text-3xl font-mono font-bold text-slate-900 dark:text-white tabular-nums tracking-tight">
                  {m.value}
                </div>
                <div className="text-xs font-medium text-slate-700 dark:text-slate-300 mt-1">{m.label}</div>
                <div className="text-[11px] text-slate-400 font-mono mt-0.5">{m.detail}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Core Architectural Capabilities */}
      <section className="py-20 px-6 max-w-7xl mx-auto">
        <div className="mb-12">
          <div className="text-[11px] font-mono uppercase tracking-wider text-emerald-600 dark:text-emerald-400 font-semibold">
            Architectural Engine
          </div>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white mt-1">
            Engineered for Retail Precision
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1 max-w-xl">
            A unified operations stack connecting point-of-sale terminals directly to warehouse batches, supplier contracts, and executive financial ledgers.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {capabilities.map((c, i) => {
            const Icon = c.icon;
            return (
              <div
                key={i}
                className="p-6 rounded-2xl bg-slate-50/70 dark:bg-obsidian-900/60 border border-slate-200/80 dark:border-white/[0.08] hover:border-slate-300 dark:hover:border-white/[0.15] transition"
              >
                <div className="flex items-center justify-between mb-4">
                  <div className="p-2.5 rounded-xl bg-white dark:bg-obsidian-800 border border-slate-200/60 dark:border-white/[0.06] text-slate-900 dark:text-white">
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="text-[10px] font-mono tracking-wider text-slate-400 dark:text-slate-500 font-semibold">
                    {c.tag}
                  </span>
                </div>
                <h3 className="text-base font-semibold text-slate-900 dark:text-white tracking-tight">
                  {c.title}
                </h3>
                <p className="text-xs text-slate-600 dark:text-slate-400 mt-2 leading-relaxed font-normal">
                  {c.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Terminal Preview Block */}
      <section className="py-16 px-6 bg-slate-50 dark:bg-obsidian-900/40 border-y border-slate-200/80 dark:border-white/[0.08]">
        <div className="max-w-5xl mx-auto">
          <div className="rounded-2xl bg-white dark:bg-obsidian-950 border border-slate-200/80 dark:border-white/[0.08] shadow-card overflow-hidden">
            {/* Terminal Header */}
            <div className="px-5 py-3 border-b border-slate-100 dark:border-white/[0.06] flex items-center justify-between bg-slate-50/50 dark:bg-obsidian-900/50">
              <div className="flex items-center gap-2">
                <span className="w-2.5 h-2.5 rounded-full bg-slate-300 dark:bg-obsidian-700" />
                <span className="w-2.5 h-2.5 rounded-full bg-slate-300 dark:bg-obsidian-700" />
                <span className="w-2.5 h-2.5 rounded-full bg-slate-300 dark:bg-obsidian-700" />
                <span className="ml-3 text-[11px] font-mono text-slate-400">stocksense-telemetry-feed — live</span>
              </div>
              <div className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5">
                <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                CONNECTED 127.0.0.1:8000
              </div>
            </div>

            {/* Terminal Content Mock */}
            <div className="p-6 font-mono text-xs space-y-3 bg-white dark:bg-obsidian-950">
              <div className="text-slate-400 dark:text-slate-500">
                [SYSTEM_INIT] StockSense multi-tenant store context verified: <span className="text-slate-900 dark:text-white font-semibold">StockSense Central Supermarket (STR-01)</span>
              </div>
              <div className="text-slate-600 dark:text-slate-400">
                [FEFO_DISPATCH] Batch #BATCH-2026-001 (Whole Milk 1L) allocated: expiry in 12 days. Position: 1/4.
              </div>
              <div className="text-emerald-600 dark:text-emerald-400">
                [POS_EVENT] INV-2026-0042 settled via CASH — Total: $48.20 — Latency: 62ms
              </div>
              <div className="text-amber-600 dark:text-amber-400">
                [PURCHASE_AUTO] Apex Food Wholesale PO generated: 4 linked SKU allocations below MOQ.
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-10 px-6 max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-400 font-mono">
        <div>© 2026 StockSense Enterprise. All rights reserved.</div>
        <div className="flex items-center gap-6">
          {isAuthenticated ? (
            <Link to={dashboardPath} className="hover:text-slate-900 dark:hover:text-white transition">
              {portalLabel}
            </Link>
          ) : (
            <>
              <Link to="/staff/login" className="hover:text-slate-900 dark:hover:text-white transition">
                Staff Login
              </Link>
              <Link to="/register" className="hover:text-slate-900 dark:hover:text-white transition">
                Register
              </Link>
            </>
          )}
          <span>v2.4.0-stable</span>
        </div>
      </footer>
    </div>
  );
};
