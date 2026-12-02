import React, { useState, useEffect } from 'react';
import {
  Sparkles,
  TrendingUp,
  AlertOctagon,
  ArrowRight,
  Boxes,
  Zap,
  CheckCircle,
  HelpCircle,
  RefreshCw,
} from 'lucide-react';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Area,
  AreaChart,
} from 'recharts';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { useNavigate } from 'react-router-dom';

export const AIInsights = () => {
  const [reorderRecs, setReorderRecs] = useState([]);
  const [intelligence, setIntelligence] = useState(null);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [forecastHorizon, setForecastHorizon] = useState(7);
  const [forecastData, setForecastData] = useState(null);
  const [productsList, setProductsList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [forecastLoading, setForecastLoading] = useState(false);
  const navigate = useNavigate();

  const [loadError, setLoadError] = useState(null);

  const fetchCoreAI = async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const results = await Promise.allSettled([
        api.get('/ai/reorder-recommendations'),
        api.get('/ai/inventory-intelligence'),
        api.get('/products?limit=50'),
      ]);

      if (results[0].status === 'fulfilled') {
        setReorderRecs(results[0].value.data || []);
      }
      if (results[1].status === 'fulfilled') {
        setIntelligence(results[1].value.data || null);
      }
      if (results[2].status === 'fulfilled') {
        const prods = results[2].value.data || [];
        setProductsList(prods);
        if (prods.length > 0 && !selectedProduct) {
          setSelectedProduct(prods[0]);
        }
      }

      if (results.every(r => r.status === 'rejected')) {
        setLoadError('Unable to connect to AI Engine. Please check backend connection.');
      }
    } catch (err) {
      console.error('Failed to load AI Insights:', err);
      setLoadError('Unexpected error loading demand intelligence.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCoreAI();
  }, []);

  useEffect(() => {
    if (!selectedProduct) return;
    const loadForecast = async () => {
      setForecastLoading(true);
      try {
        const res = await api.get(`/ai/forecast/${selectedProduct.id}?horizon=${forecastHorizon}`);
        setForecastData(res.data);
      } catch (err) {
        console.error('Failed to generate product forecast:', err);
      } finally {
        setForecastLoading(false);
      }
    };
    loadForecast();
  }, [selectedProduct, forecastHorizon]);

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[50vh]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
          <p className="text-xs text-slate-500 font-medium">Running machine learning demand models...</p>
        </div>
      </div>
    );
  }

  const getUrgencyBadge = (urgency) => {
    switch (urgency) {
      case 'Critical':
        return <Badge variant="danger" size="sm">CRITICAL (OUT OF STOCK)</Badge>;
      case 'High':
        return <Badge variant="warning" size="sm">HIGH (BELOW ROP)</Badge>;
      case 'Overstocked':
        return <Badge variant="purple" size="sm">OVERSTOCKED</Badge>;
      default:
        return <Badge variant="success" size="sm">NORMAL BUFFER</Badge>;
    }
  };

  return (
    <div className="space-y-6 font-sans">
      {/* Top Banner */}
      <div className="pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div className="flex items-center gap-2 mb-1">
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Demand Signals & Replenishment Intelligence
          </h1>
          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200/60 dark:border-emerald-800/40">
            PROBABILISTIC MODEL
          </span>
        </div>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Statistically grounded replenishment planning, dynamic safety stock formulas, and time-series demand predictions.
        </p>
      </div>

      {/* Section 1: Reorder Recommendations */}
      <Card
        title="Automated Replenishment Directives"
        subtitle="Calculated with: Reorder Point = Lead-Time Demand + Safety Stock (95% Service Level)"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Product & SKU</th>
                <th className="px-5 py-3">Available / Lead</th>
                <th className="px-5 py-3">Daily Burn</th>
                <th className="px-5 py-3">Safety Stock</th>
                <th className="px-5 py-3">Reorder Point (ROP)</th>
                <th className="px-5 py-3">Recommended</th>
                <th className="px-5 py-3">Urgency</th>
                <th className="px-5 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {reorderRecs.map((r) => (
                <tr key={r.product_id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <td className="px-5 py-3.5">
                    <span className="font-semibold text-slate-900 dark:text-white">{r.product_name}</span>
                    <div className="flex items-center gap-1.5 flex-wrap mt-0.5">
                      <span className="text-[10px] text-slate-400 font-mono">{r.sku} • {r.supplier_name}</span>
                      {r.is_preferred_supplier && (
                        <span className="text-[9px] font-mono px-1 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200/60 dark:border-emerald-800/40">
                          Preferred
                        </span>
                      )}
                      {r.alternative_suppliers && r.alternative_suppliers.length > 0 && (
                        <span
                          title={r.alternative_suppliers.map(a => `${a.supplier_name} ($${a.purchase_price}, ${a.lead_time_days}d lead)`).join(' | ')}
                          className="text-[9px] font-mono px-1 py-0.5 rounded bg-slate-100 dark:bg-obsidian-800 text-slate-500 dark:text-slate-400 cursor-help"
                        >
                          +{r.alternative_suppliers.length} alt
                        </span>
                      )}
                    </div>
                  </td>
                  <td className="px-5 py-3.5 font-mono">
                    <span className="font-semibold text-slate-800 dark:text-slate-200">{r.available_stock} units</span>
                    <span className="text-[10px] text-slate-400 block">{r.lead_time_days}d lead</span>
                  </td>
                  <td className="px-5 py-3.5 font-mono text-slate-700 dark:text-slate-300">
                    {r.average_daily_demand}/d
                  </td>
                  <td className="px-5 py-3.5 font-mono text-slate-400">+{r.safety_stock}</td>
                  <td className="px-5 py-3.5 font-mono font-bold text-slate-900 dark:text-white">
                    {r.reorder_point}
                  </td>
                  <td className="px-5 py-3.5 font-mono">
                    <span className="font-bold text-slate-900 dark:text-white tabular-nums">
                      {r.recommended_quantity} units
                    </span>
                    <span className="text-[10px] text-slate-400 block">Est: ${r.estimated_cost.toFixed(2)}</span>
                  </td>
                  <td className="px-5 py-3.5">{getUrgencyBadge(r.urgency)}</td>
                  <td className="px-5 py-3.5 text-right">
                    {r.recommended_quantity > 0 && (
                      <Button
                        size="sm"
                        variant={r.urgency === 'Critical' ? 'danger' : 'secondary'}
                        onClick={() => navigate('/manager/purchases')}
                      >
                        Create PO
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Section 2: Machine Learning Demand Forecast */}
      <Card
        title="Product-Level ML Demand Forecast"
        subtitle="Autoregressive time-series model with calendar seasonality and prediction intervals"
        headerAction={
          <div className="flex items-center gap-3">
            <select
              value={selectedProduct?.id || ''}
              onChange={(e) => {
                const p = productsList.find((x) => x.id === parseInt(e.target.value));
                if (p) setSelectedProduct(p);
              }}
              className="px-3 py-1.5 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-semibold"
            >
              {productsList.map((p) => (
                <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
              ))}
            </select>

            <div className="flex rounded-lg border border-slate-200 dark:border-slate-700 overflow-hidden text-xs">
              <button
                onClick={() => setForecastHorizon(7)}
                className={`px-2.5 py-1 font-semibold ${
                  forecastHorizon === 7 ? 'bg-brand-600 text-white' : 'bg-slate-50 dark:bg-slate-800 text-slate-600'
                }`}
              >
                7 Days
              </button>
              <button
                onClick={() => setForecastHorizon(30)}
                className={`px-2.5 py-1 font-semibold ${
                  forecastHorizon === 30 ? 'bg-brand-600 text-white' : 'bg-slate-50 dark:bg-slate-800 text-slate-600'
                }`}
              >
                30 Days
              </button>
            </div>
          </div>
        }
      >
        {forecastLoading ? (
          <div className="h-64 flex items-center justify-center text-xs text-slate-400">
            Evaluating time features and computing model weights...
          </div>
        ) : forecastData ? (
          <div className="space-y-6">
            {/* Metric pill bar */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800 text-xs">
              <div>
                <span className="text-slate-400 block text-[11px]">Total Expected Demand</span>
                <span className="font-extrabold text-base text-slate-900 dark:text-white">
                  {forecastData.total_predicted_demand} units
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Daily Average</span>
                <span className="font-bold text-base text-brand-600 dark:text-brand-400">
                  {forecastData.daily_average_demand} units/day
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Forecast Accuracy Confidence</span>
                <span className="font-bold text-base text-emerald-600 dark:text-emerald-400">
                  {(forecastData.confidence_score * 100).toFixed(0)}%
                </span>
              </div>
              <div>
                <span className="text-slate-400 block text-[11px]">Validation Metric (WAPE)</span>
                <span className="font-mono font-bold text-base text-slate-700 dark:text-slate-300">
                  {forecastData.evaluation_metrics.WAPE} (MAE: {forecastData.evaluation_metrics.MAE})
                </span>
              </div>
            </div>

            {/* Prediction Interval Chart */}
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={forecastData.forecast_points}>
                  <defs>
                    <linearGradient id="forecastFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#6366f1" stopOpacity={0.4} />
                      <stop offset="95%" stopColor="#6366f1" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} opacity={0.15} />
                  <XAxis dataKey="date" tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
                  <YAxis tick={{ fontSize: 10 }} tickLine={false} axisLine={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '12px', fontSize: '12px', color: '#fff' }}
                  />
                  <Area type="monotone" dataKey="upper_bound" name="Upper Confidence Bound" stroke="#818cf8" strokeDasharray="3 3" fill="transparent" />
                  <Area type="monotone" dataKey="predicted_quantity" name="Predicted Demand" stroke="#6366f1" strokeWidth={3} fillOpacity={1} fill="url(#forecastFill)" />
                  <Area type="monotone" dataKey="lower_bound" name="Lower Confidence Bound" stroke="#818cf8" strokeDasharray="3 3" fill="transparent" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        ) : null}
      </Card>

      {/* Section 3: Inventory Velocity Intelligence Matrix */}
      {intelligence && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <Card title="⚡ Fast-Moving Items" subtitle="High sales velocity (>1.5 units/day)">
            <div className="space-y-3">
              {intelligence.fast_moving.map((item) => (
                <div key={item.product_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800 text-xs">
                  <div className="flex justify-between font-bold text-slate-800 dark:text-slate-200">
                    <span>{item.product_name}</span>
                    <span className="text-emerald-600">{item.sales_velocity_daily} / day</span>
                  </div>
                  <p className="text-[10px] text-slate-400 mt-1">{item.status_recommendation}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card title="⏳ Slow & Non-Moving Stock" subtitle="Moderate to zero velocity in last 30d">
            <div className="space-y-3">
              {intelligence.slow_moving.slice(0, 3).map((item) => (
                <div key={item.product_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800 text-xs">
                  <div className="flex justify-between font-bold text-slate-800 dark:text-slate-200">
                    <span>{item.product_name}</span>
                    <span className="text-amber-600">{item.current_stock} in stock</span>
                  </div>
                  <p className="text-[10px] text-slate-400 mt-1">{item.days_of_supply} days of supply</p>
                </div>
              ))}
            </div>
          </Card>

          <Card title="🛑 Dead Stock Alerts" subtitle="Zero sales in 60d or capital locked">
            <div className="space-y-3">
              {intelligence.dead_stock.length === 0 ? (
                <div className="p-6 text-center text-xs text-slate-400">Zero dead stock detected. Healthy turnover!</div>
              ) : (
                intelligence.dead_stock.map((item) => (
                  <div key={item.product_id} className="p-3 rounded-xl bg-rose-50/50 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-900/40 text-xs">
                    <div className="flex justify-between font-bold text-rose-800 dark:text-rose-200">
                      <span>{item.product_name}</span>
                      <span>{item.current_stock} units</span>
                    </div>
                    <p className="text-[10px] text-rose-600 dark:text-rose-300 mt-1">{item.status_recommendation}</p>
                  </div>
                ))
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
