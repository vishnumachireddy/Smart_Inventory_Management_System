import React, { useState, useEffect } from 'react';
import {
  Package,
  DollarSign,
  TrendingUp,
  AlertTriangle,
  Clock,
  ShoppingCart,
  Boxes,
  ArrowUpRight,
  Sparkles,
  Layers,
  ArrowRight,
  ShieldAlert,
} from 'lucide-react';
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  PieChart,
  Pie,
  Cell,
} from 'recharts';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { useNavigate } from 'react-router-dom';

// Sophisticated, Distinct Multi-Sector Category Palette
const CATEGORY_TONES = [
  '#10b981', // Emerald (Fresh Produce / Dairy)
  '#3b82f6', // Electric Cobalt (Beverages / Packaged)
  '#f59e0b', // Signal Amber (Bakery & Grains)
  '#8b5cf6', // Violet (Pantry)
  '#f43f5e', // Coral (Meat / Deli)
  '#06b6d4', // Cyan (Household / Snacks)
];

export const Dashboard = () => {
  const [metrics, setMetrics] = useState(null);
  const [loadingMetrics, setLoadingMetrics] = useState(true);

  const [salesTrend, setSalesTrend] = useState([]);
  const [loadingTrend, setLoadingTrend] = useState(true);

  const [categorySales, setCategorySales] = useState([]);
  const [loadingCategory, setLoadingCategory] = useState(true);

  const [topProducts, setTopProducts] = useState([]);
  const [loadingTopProducts, setLoadingTopProducts] = useState(true);

  const [recentSales, setRecentSales] = useState([]);
  const [loadingRecentSales, setLoadingRecentSales] = useState(true);

  const navigate = useNavigate();

  useEffect(() => {
    // Concurrently fetch dashboard telemetry
    api.get('/dashboard/metrics')
      .then((res) => setMetrics(res.data))
      .catch((err) => console.error('Metrics fetch error:', err))
      .finally(() => setLoadingMetrics(false));

    api.get('/dashboard/sales-trend?days=14')
      .then((res) => setSalesTrend(res.data))
      .catch((err) => console.error('Sales trend fetch error:', err))
      .finally(() => setLoadingTrend(false));

    api.get('/dashboard/category-sales')
      .then((res) => setCategorySales(res.data))
      .catch((err) => console.error('Category sales fetch error:', err))
      .finally(() => setLoadingCategory(false));

    api.get('/dashboard/top-products?limit=5')
      .then((res) => setTopProducts(res.data))
      .catch((err) => console.error('Top products fetch error:', err))
      .finally(() => setLoadingTopProducts(false));

    api.get('/sales?limit=6')
      .then((res) => setRecentSales(res.data))
      .catch((err) => console.error('Recent sales fetch error:', err))
      .finally(() => setLoadingRecentSales(false));
  }, []);

  return (
    <div className="space-y-6 font-sans">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold tracking-tight text-slate-950 dark:text-white">
              Executive Telemetry & Operations
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/25 font-bold">
              ● REAL-TIME
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 font-normal">
            Continuous inventory valuation, FEFO shelf-life auditing, and POS transaction velocity.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => window.dispatchEvent(new Event('open-ai-assistant'))}
          >
            <Sparkles className="w-3.5 h-3.5 text-purple-500 dark:text-purple-400" />
            Operations AI
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate('/manager/pos')}>
            <ShoppingCart className="w-3.5 h-3.5" />
            Launch POS
          </Button>
        </div>
      </div>

      {/* Primary Telemetry: 2 Executive Hero Cards (Valuation & Revenue) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Hero Card 1: Valuation (Emerald) */}
        <div className="p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-emerald-500 rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold">
              Total Inventory Asset Valuation
            </span>
            <div className="p-2 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
              <Boxes className="w-4 h-4" />
            </div>
          </div>
          {loadingMetrics ? (
            <div className="h-8 w-32 bg-slate-200 dark:bg-obsidian-800 animate-pulse rounded my-1" />
          ) : (
            <div className="text-2xl sm:text-3xl font-bold font-mono text-slate-950 dark:text-white tabular-nums tracking-tight">
              ${metrics?.total_inventory_valuation?.toLocaleString('en-US', { minimumFractionDigits: 2 }) || '0.00'}
            </div>
          )}
          <div className="text-xs text-slate-400 mt-2 flex items-center justify-between font-mono pt-2 border-t border-slate-100 dark:border-white/[0.04]">
            <span>{metrics?.total_stock_quantity || 0} units audited across catalogue</span>
            <Badge variant="primary" size="sm">FEFO ACTIVE</Badge>
          </div>
        </div>

        {/* Hero Card 2: Today Revenue (Electric Cobalt) */}
        <div className="p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-blue-500 rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold">
              Today's Gross Sales Revenue
            </span>
            <div className="p-2 rounded-lg bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20">
              <DollarSign className="w-4 h-4" />
            </div>
          </div>
          {loadingMetrics ? (
            <div className="h-8 w-28 bg-slate-200 dark:bg-obsidian-800 animate-pulse rounded my-1" />
          ) : (
            <div className="text-2xl sm:text-3xl font-bold font-mono text-slate-950 dark:text-white tabular-nums tracking-tight">
              ${metrics?.today_revenue?.toLocaleString('en-US', { minimumFractionDigits: 2 }) || '0.00'}
            </div>
          )}
          <div className="text-xs text-slate-400 mt-2 flex items-center justify-between font-mono pt-2 border-t border-slate-100 dark:border-white/[0.04]">
            <span>Estimated gross margin:</span>
            <span className={`font-semibold text-xs ${
              (metrics?.estimated_gross_profit || 0) >= 0
                ? 'text-emerald-600 dark:text-emerald-400'
                : 'text-amber-600 dark:text-amber-400'
            }`}>
              {(metrics?.estimated_gross_profit || 0) >= 0
                ? `+$${(metrics?.estimated_gross_profit || 0).toLocaleString('en-US', { minimumFractionDigits: 2 })}`
                : `-$${Math.abs(metrics?.estimated_gross_profit || 0).toLocaleString('en-US', { minimumFractionDigits: 2 })}`}
            </span>
          </div>
        </div>
      </div>

      {/* Operations Alert & Inventory Health Strip (4 Distinct Color-Coded Tiles) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {/* KPI 3: Total Products / SKUs (Indigo) */}
        <div className="p-3.5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-indigo-500 rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold truncate">
              Catalog SKUs
            </span>
            <div className="p-1 rounded-md bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border border-indigo-500/20 shrink-0">
              <Package className="w-3.5 h-3.5" />
            </div>
          </div>
          {loadingMetrics ? (
            <div className="h-6 w-14 bg-slate-200 dark:bg-obsidian-800 animate-pulse rounded my-0.5" />
          ) : (
            <div className="text-xl font-bold font-mono text-slate-950 dark:text-white tabular-nums">
              {metrics?.total_products || 0}
            </div>
          )}
          <div className="text-[10px] text-slate-400 mt-1 flex items-center justify-between font-mono">
            <span>Active Items</span>
            <Badge variant="cyan" size="sm">ONLINE</Badge>
          </div>
        </div>

        {/* KPI 4: Low Stock Alerts (Signal Amber) */}
        <div className="p-3.5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-amber-500 rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold truncate">
              Low Stock
            </span>
            <div className="p-1 rounded-md bg-amber-500/10 text-amber-600 dark:text-amber-400 border border-amber-500/20 shrink-0">
              <AlertTriangle className="w-3.5 h-3.5" />
            </div>
          </div>
          {loadingMetrics ? (
            <div className="h-6 w-12 bg-slate-200 dark:bg-obsidian-800 animate-pulse rounded my-0.5" />
          ) : (
            <div className={`text-xl font-bold font-mono tabular-nums ${
              (metrics?.low_stock_count || 0) > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-950 dark:text-white'
            }`}>
              {metrics?.low_stock_count ?? 0}
            </div>
          )}
          <div className="text-[10px] text-slate-400 mt-1 flex items-center justify-between font-mono">
            <span>Out of Stock</span>
            <span className={(metrics?.out_of_stock_count || 0) > 0 ? 'text-rose-600 dark:text-rose-400 font-bold' : ''}>
              {metrics?.out_of_stock_count || 0} SKUs
            </span>
          </div>
        </div>

        {/* KPI 5: Expiry Soon Batches (Signal Crimson) */}
        <div className="p-3.5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-rose-500 rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold truncate">
              Expiring &lt;30d
            </span>
            <div className="p-1 rounded-md bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20 shrink-0">
              <Clock className="w-3.5 h-3.5" />
            </div>
          </div>
          {loadingMetrics ? (
            <div className="h-6 w-12 bg-slate-200 dark:bg-obsidian-800 animate-pulse rounded my-0.5" />
          ) : (
            <div className={`text-xl font-bold font-mono tabular-nums ${
              (metrics?.expiring_soon_count || 0) > 0 ? 'text-rose-600 dark:text-rose-400' : 'text-slate-950 dark:text-white'
            }`}>
              {metrics?.expiring_soon_count ?? 0}
            </div>
          )}
          <div className="text-[10px] text-slate-400 mt-1 flex items-center justify-between font-mono">
            <span>Expired Batches</span>
            <span className={(metrics?.expired_batches_count || 0) > 0 ? 'text-rose-600 dark:text-rose-400 font-bold' : ''}>
              {metrics?.expired_batches_count || 0}
            </span>
          </div>
        </div>

        {/* KPI 6: Pending Inbound POs (Violet) */}
        <div className="p-3.5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-2 border-t-purple-500 rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition">
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 dark:text-slate-400 font-semibold truncate">
              Inbound POs
            </span>
            <div className="p-1 rounded-md bg-purple-500/10 text-purple-600 dark:text-purple-400 border border-purple-500/20 shrink-0">
              <ShoppingCart className="w-3.5 h-3.5" />
            </div>
          </div>
          {loadingMetrics ? (
            <div className="h-6 w-12 bg-slate-200 dark:bg-obsidian-800 animate-pulse rounded my-0.5" />
          ) : (
            <div className="text-xl font-bold font-mono text-slate-950 dark:text-white tabular-nums">
              {metrics?.pending_po_count ?? 0}
            </div>
          )}
          <div className="text-[10px] text-slate-400 mt-1 flex items-center justify-between font-mono">
            <span>Procurement</span>
            <Badge variant="purple" size="sm">IN TRANSIT</Badge>
          </div>
        </div>
      </div>

      {/* Charts Section: Area Velocity (Blue & Emerald) & Category Donut (Multi-Tone) */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Sales & Profit Velocity Trend */}
        <div className="lg:col-span-2">
          <Card
            title="Revenue & Gross Profit Velocity (14-Day Cycle)"
            subtitle="Audited POS revenue vs estimated product margin"
            headerAction={
              <div className="flex items-center gap-3 text-xs font-mono">
                <span className="flex items-center gap-1.5 text-blue-600 dark:text-blue-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-blue-500" /> Revenue
                </span>
                <span className="flex items-center gap-1.5 text-emerald-600 dark:text-emerald-400">
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" /> Profit
                </span>
              </div>
            }
          >
            <div className="h-68 w-full flex items-center justify-center">
              {loadingTrend ? (
                <div className="flex flex-col items-center gap-2 text-slate-400 text-xs">
                  <div className="w-5 h-5 border-2 border-blue-500 border-t-transparent rounded-full animate-spin" />
                  <span className="font-mono text-[11px]">Loading trend stream...</span>
                </div>
              ) : salesTrend.length === 0 ? (
                <p className="text-xs text-slate-400 font-mono">No trend signals recorded.</p>
              ) : (
                <ResponsiveContainer width="100%" height={260}>
                  <AreaChart data={salesTrend}>
                    <defs>
                      <linearGradient id="colorRev" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.0} />
                      </linearGradient>
                      <linearGradient id="colorProf" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                        <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" vertical={false} opacity={0.12} stroke="#64748b" />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 10, fill: '#94a3b8', fontFamily: 'monospace' }}
                      tickLine={false}
                      axisLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 10, fill: '#94a3b8', fontFamily: 'monospace' }}
                      tickLine={false}
                      axisLine={false}
                      tickFormatter={(v) => `$${v}`}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#090b10',
                        borderColor: 'rgba(255,255,255,0.15)',
                        borderRadius: '8px',
                        fontSize: '11px',
                        fontFamily: 'monospace',
                        color: '#f8fafc',
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="revenue"
                      name="Revenue ($)"
                      stroke="#3b82f6"
                      strokeWidth={2.5}
                      fillOpacity={1}
                      fill="url(#colorRev)"
                    />
                    <Area
                      type="monotone"
                      dataKey="profit"
                      name="Gross Profit ($)"
                      stroke="#10b981"
                      strokeWidth={2}
                      fillOpacity={1}
                      fill="url(#colorProf)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>
        </div>

        {/* Sales by Category: Rich Multi-Sector Donut */}
        <div className="lg:col-span-1">
          <Card
            title="Category Share"
            subtitle="Departmental revenue allocation"
          >
            <div className="h-68 w-full flex flex-col items-center justify-center">
              {loadingCategory ? (
                <div className="flex flex-col items-center gap-2 text-slate-400 text-xs">
                  <div className="w-5 h-5 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin" />
                  <span className="font-mono text-[11px]">Loading categories...</span>
                </div>
              ) : categorySales.length === 0 ? (
                <p className="text-xs text-slate-400 font-mono">No sales data recorded.</p>
              ) : (
                <>
                  <div className="h-44 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <PieChart>
                        <Pie
                          data={categorySales}
                          dataKey="sales_value"
                          nameKey="category_name"
                          cx="50%"
                          cy="50%"
                          innerRadius={50}
                          outerRadius={75}
                          paddingAngle={3}
                        >
                          {categorySales.map((entry, index) => (
                            <Cell
                              key={`cell-${index}`}
                              fill={CATEGORY_TONES[index % CATEGORY_TONES.length]}
                              stroke="rgba(0,0,0,0.2)"
                              strokeWidth={1}
                            />
                          ))}
                        </Pie>
                        <Tooltip
                          formatter={(v) => `$${Number(v).toFixed(2)}`}
                          contentStyle={{
                            backgroundColor: '#090b10',
                            borderColor: 'rgba(255,255,255,0.15)',
                            borderRadius: '8px',
                            fontSize: '11px',
                            fontFamily: 'monospace',
                            color: '#f8fafc',
                          }}
                        />
                      </PieChart>
                    </ResponsiveContainer>
                  </div>
                  {/* Category Legend list with distinct color dots */}
                  <div className="w-full mt-2 space-y-1.5 max-h-24 overflow-y-auto pr-1">
                    {categorySales.slice(0, 5).map((c, i) => (
                      <div key={i} className="flex items-center justify-between text-xs font-mono">
                        <div className="flex items-center gap-2 truncate">
                          <span
                            className="w-2.5 h-2.5 rounded-sm shrink-0 shadow-sm"
                            style={{ backgroundColor: CATEGORY_TONES[i % CATEGORY_TONES.length] }}
                          />
                          <span className="truncate text-slate-700 dark:text-slate-300 font-medium">
                            {c.category_name}
                          </span>
                        </div>
                        <span className="font-bold text-slate-900 dark:text-white tabular-nums">
                          ${c.sales_value?.toFixed(2)}
                        </span>
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* Bottom Grid: Top SKUs and Recent POS Transactions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top Performing Products */}
        <Card
          title="Leading Products by Velocity"
          subtitle="Top generating inventory items by sales volume"
        >
          {loadingTopProducts ? (
            <div className="space-y-2">
              {[1, 2, 3].map((n) => (
                <div key={n} className="h-12 bg-slate-100 dark:bg-obsidian-850 rounded-lg animate-pulse" />
              ))}
            </div>
          ) : topProducts.length === 0 ? (
            <p className="text-xs text-slate-400 py-6 text-center font-mono">No product sales yet.</p>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {topProducts.map((p, i) => (
                <div key={p.product_id} className="py-2.5 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <span className={`w-5 h-5 rounded font-mono text-[10px] font-bold flex items-center justify-center ${
                      i === 0
                        ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400 border border-amber-500/30'
                        : i === 1
                        ? 'bg-slate-200 dark:bg-obsidian-800 text-slate-600 dark:text-slate-300'
                        : 'bg-slate-100 dark:bg-obsidian-850 text-slate-500'
                    }`}>
                      {i + 1}
                    </span>
                    <div>
                      <p className="text-xs font-semibold text-slate-900 dark:text-white">{p.product_name}</p>
                      <p className="text-[10px] text-slate-400 font-mono">SKU: {p.sku}</p>
                    </div>
                  </div>
                  <div className="text-right font-mono">
                    <p className="text-xs font-bold text-slate-900 dark:text-white tabular-nums">
                      ${p.revenue.toFixed(2)}
                    </p>
                    <p className="text-[10px] text-emerald-600 dark:text-emerald-400 font-semibold">
                      {p.units_sold} units
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Recent Transactions */}
        <Card
          title="Recent Checkout Transactions"
          subtitle="Settled sales ledger records"
          headerAction={
            <Button variant="ghost" size="sm" onClick={() => navigate('/manager/sales')}>
              View Ledger
              <ArrowRight className="w-3.5 h-3.5 ml-1 text-emerald-500" />
            </Button>
          }
        >
          {loadingRecentSales ? (
            <div className="space-y-2">
              {[1, 2, 3].map((n) => (
                <div key={n} className="h-12 bg-slate-100 dark:bg-obsidian-850 rounded-lg animate-pulse" />
              ))}
            </div>
          ) : recentSales.length === 0 ? (
            <p className="text-xs text-slate-400 py-6 text-center font-mono">No transactions recorded.</p>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {recentSales.map((s) => (
                <div key={s.id} className="py-2.5 flex items-center justify-between">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-mono font-semibold text-slate-900 dark:text-white">
                        {s.invoice_number}
                      </span>
                      <Badge
                        variant={
                          s.payment_method === 'cash'
                            ? 'success'
                            : s.payment_method === 'card'
                            ? 'info'
                            : 'purple'
                        }
                        size="sm"
                      >
                        {s.payment_method.toUpperCase()}
                      </Badge>
                    </div>
                    <p className="text-[10px] text-slate-400 mt-0.5 font-mono">
                      {s.customer_name || 'Walk-in'} • {s.items?.length || 1} items
                    </p>
                  </div>
                  <div className="text-right font-mono">
                    <span className="text-xs font-bold text-slate-900 dark:text-white tabular-nums">
                      ${s.total_amount.toFixed(2)}
                    </span>
                    <p className="text-[10px] text-slate-400">
                      {new Date(s.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
};
