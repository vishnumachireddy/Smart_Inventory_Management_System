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
  BarChart,
  Bar,
} from 'recharts';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { useNavigate } from 'react-router-dom';

const PIE_COLORS = ['#6366f1', '#10b981', '#f59e0b', '#ec4899', '#8b5cf6', '#06b6d4'];

export const Dashboard = () => {
  const [metrics, setMetrics] = useState(null);
  const [salesTrend, setSalesTrend] = useState([]);
  const [categorySales, setCategorySales] = useState([]);
  const [topProducts, setTopProducts] = useState([]);
  const [recentSales, setRecentSales] = useState([]);
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        const [mRes, tRes, cRes, pRes, sRes] = await Promise.all([
          api.get('/dashboard/metrics'),
          api.get('/dashboard/sales-trend?days=14'),
          api.get('/dashboard/category-sales'),
          api.get('/dashboard/top-products?limit=5'),
          api.get('/sales?limit=6'),
        ]);
        setMetrics(mRes.data);
        setSalesTrend(tRes.data);
        setCategorySales(cRes.data);
        setTopProducts(pRes.data);
        setRecentSales(sRes.data);
      } catch (err) {
        console.error('Error fetching dashboard data:', err);
      } finally {
        setLoading(false);
      }
    };

    fetchDashboardData();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
          <p className="text-xs text-slate-500 font-medium">Loading live business dashboard...</p>
        </div>
      </div>
    );
  }

  const kpis = [
    {
      title: 'Total Products',
      value: metrics?.total_products || 0,
      sub: `${metrics?.total_stock_quantity || 0} units on hand`,
      icon: Package,
      color: 'text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-950/60',
    },
    {
      title: 'Inventory Valuation',
      value: `$${metrics?.total_inventory_valuation?.toLocaleString('en-US', { minimumFractionDigits: 2 }) || '0.00'}`,
      sub: 'Asset cost valuation',
      icon: Boxes,
      color: 'text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-950/60',
    },
    {
      title: "Today's Revenue",
      value: `$${metrics?.today_revenue?.toLocaleString('en-US', { minimumFractionDigits: 2 }) || '0.00'}`,
      sub: `Gross Profit: $${metrics?.estimated_gross_profit?.toLocaleString('en-US', { minimumFractionDigits: 2 }) || '0.00'}`,
      icon: DollarSign,
      color: 'text-blue-600 dark:text-blue-400 bg-blue-50 dark:bg-blue-950/60',
    },
    {
      title: 'Low Stock Alerts',
      value: metrics?.low_stock_count || 0,
      sub: `${metrics?.out_of_stock_count || 0} out of stock`,
      icon: AlertTriangle,
      color: 'text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-950/60',
      alert: (metrics?.low_stock_count || 0) > 0,
    },
    {
      title: 'Expiring Soon (<30d)',
      value: metrics?.expiring_soon_count || 0,
      sub: `${metrics?.expired_batches_count || 0} expired batches`,
      icon: Clock,
      color: 'text-rose-600 dark:text-rose-400 bg-rose-50 dark:bg-rose-950/60',
      alert: (metrics?.expired_batches_count || 0) > 0,
    },
    {
      title: 'Pending Purchase Orders',
      value: metrics?.pending_po_count || 0,
      sub: 'Awaiting supplier delivery',
      icon: ShoppingCart,
      color: 'text-purple-600 dark:text-purple-400 bg-purple-50 dark:bg-purple-950/60',
    },
  ];

  return (
    <div className="space-y-8">
      {/* Header Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black tracking-tight text-slate-900 dark:text-white">
            Executive Retail Dashboard
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Real-time stock levels, automated alerts, and machine-learning powered demand intelligence.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Button variant="outline" size="sm" onClick={() => navigate('/ai-assistant')}>
            <Sparkles className="w-3.5 h-3.5 text-brand-600" />
            Ask AI Assistant
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate('/pos')}>
            <ShoppingCart className="w-3.5 h-3.5" />
            Open POS Register
          </Button>
        </div>
      </div>

      {/* KPI Cards Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {kpis.map((kpi, idx) => (
          <div
            key={idx}
            className="p-5 bg-white dark:bg-slate-900 border border-slate-200/80 dark:border-slate-800 rounded-2xl shadow-sm hover:shadow-md transition"
          >
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-semibold text-slate-500 dark:text-slate-400">{kpi.title}</span>
              <div className={`p-2 rounded-xl ${kpi.color}`}>
                <kpi.icon className="w-4 h-4" />
              </div>
            </div>
            <div className="text-xl font-extrabold text-slate-900 dark:text-white">{kpi.value}</div>
            <p className="text-[11px] text-slate-400 mt-1 truncate">{kpi.sub}</p>
          </div>
        ))}
      </div>

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Sales & Profit Revenue Trend */}
        <div className="lg:col-span-2">
          <Card title="Revenue & Profit Velocity (Last 14 Days)" subtitle="Daily sales volume vs estimated gross profit">
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={salesTrend}>
                  <defs>
                    <linearGradient id="colorRev" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0.0} />
                    </linearGradient>
                    <linearGradient id="colorProf" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} opacity={0.15} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
                  <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} tickFormatter={(v) => `$${v}`} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '12px', fontSize: '12px', color: '#fff' }}
                  />
                  <Area type="monotone" dataKey="revenue" name="Revenue ($)" stroke="#6366f1" strokeWidth={2.5} fillOpacity={1} fill="url(#colorRev)" />
                  <Area type="monotone" dataKey="profit" name="Gross Profit ($)" stroke="#10b981" strokeWidth={2} fillOpacity={1} fill="url(#colorProf)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>

        {/* Sales by Category Pie */}
        <div className="lg:col-span-1">
          <Card title="Sales by Category" subtitle="Revenue share distribution across departments">
            <div className="h-72 w-full flex items-center justify-center">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={categorySales}
                    dataKey="sales_value"
                    nameKey="category_name"
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={85}
                    paddingAngle={4}
                  >
                    {categorySales.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={PIE_COLORS[index % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(v) => `$${Number(v).toFixed(2)}`}
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '12px', fontSize: '12px', color: '#fff' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>
      </div>

      {/* Top Products & Recent Sales Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top Selling Products */}
        <Card title="Top Performing Products" subtitle="Leading items by sales volume and generated revenue">
          <div className="space-y-4">
            {topProducts.map((p, i) => (
              <div key={p.product_id} className="flex items-center justify-between p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800">
                <div className="flex items-center gap-3">
                  <span className="w-6 h-6 rounded-lg bg-brand-100 dark:bg-brand-950 text-brand-700 dark:text-brand-300 font-bold text-xs flex items-center justify-center">
                    {i + 1}
                  </span>
                  <div>
                    <p className="text-xs font-bold text-slate-800 dark:text-slate-200">{p.product_name}</p>
                    <p className="text-[11px] text-slate-400 font-mono">SKU: {p.sku}</p>
                  </div>
                </div>
                <div className="text-right">
                  <p className="text-xs font-bold text-slate-900 dark:text-white">${p.revenue.toFixed(2)}</p>
                  <p className="text-[11px] text-emerald-600 dark:text-emerald-400 font-semibold">{p.units_sold} units sold</p>
                </div>
              </div>
            ))}
          </div>
        </Card>

        {/* Recent Transactions */}
        <Card
          title="Recent Checkout Transactions"
          subtitle="Latest POS sales and payment settlement"
          headerAction={
            <Button variant="ghost" size="sm" onClick={() => navigate('/sales')}>
              View All
            </Button>
          }
        >
          <div className="space-y-3">
            {recentSales.map((s) => (
              <div key={s.id} className="flex items-center justify-between p-3 rounded-xl border border-slate-100 dark:border-slate-800/60 hover:bg-slate-50 dark:hover:bg-slate-800/30 transition">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-bold text-slate-900 dark:text-white">{s.invoice_number}</span>
                    <Badge variant="primary" size="sm">
                      {s.payment_method.toUpperCase()}
                    </Badge>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-0.5">{s.customer_name} • {s.items?.length || 1} items</p>
                </div>
                <div className="text-right">
                  <span className="text-xs font-extrabold text-slate-900 dark:text-white">${s.total_amount.toFixed(2)}</span>
                  <p className="text-[10px] text-slate-400">{new Date(s.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</p>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
