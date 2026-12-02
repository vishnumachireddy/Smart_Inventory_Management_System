import React, { useState, useEffect } from 'react';
import { Clock, AlertTriangle, CheckCircle, Search, ShieldAlert } from 'lucide-react';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';

export const Batches = () => {
  const [batches, setBatches] = useState([]);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchBatches = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/inventory/batches${filter ? `?status=${filter}` : ''}`);
      setBatches(res.data);
    } catch (err) {
      console.error('Failed to load batches:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBatches();
  }, [filter]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Batch & FEFO Expiry Tracking
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            First Expiry, First Out (FEFO) allocation engine. Batches with earliest expiry are prioritized in POS checkout.
          </p>
        </div>

        {/* Filter buttons */}
        <div className="flex items-center gap-1.5 font-mono text-xs">
          <button
            onClick={() => setFilter('')}
            className={`px-2.5 py-1.5 rounded-lg border transition ${
              filter === ''
                ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 border-transparent font-semibold'
                : 'bg-white dark:bg-obsidian-900 border-slate-200 dark:border-white/[0.08] text-slate-600 dark:text-slate-400'
            }`}
          >
            All Batches
          </button>
          <button
            onClick={() => setFilter('expiring_soon')}
            className={`px-2.5 py-1.5 rounded-lg border transition ${
              filter === 'expiring_soon'
                ? 'bg-amber-600 text-white border-transparent font-semibold'
                : 'bg-white dark:bg-obsidian-900 border-slate-200 dark:border-white/[0.08] text-slate-600 dark:text-slate-400'
            }`}
          >
            Near Expiry (&lt;30d)
          </button>
          <button
            onClick={() => setFilter('expired')}
            className={`px-2.5 py-1.5 rounded-lg border transition ${
              filter === 'expired'
                ? 'bg-rose-600 text-white border-transparent font-semibold'
                : 'bg-white dark:bg-obsidian-900 border-slate-200 dark:border-white/[0.08] text-slate-600 dark:text-slate-400'
            }`}
          >
            Expired
          </button>
        </div>
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Batch Number</th>
                <th className="px-5 py-3">Product & SKU</th>
                <th className="px-5 py-3">Mfg Date</th>
                <th className="px-5 py-3">Expiry Date</th>
                <th className="px-5 py-3">Days Left</th>
                <th className="px-5 py-3">Current Stock</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <td className="px-5 py-3.5 font-mono font-semibold text-slate-900 dark:text-white">
                    {b.batch_number}
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="font-semibold text-slate-900 dark:text-white">{b.product_name}</span>
                    <span className="text-[10px] text-slate-400 font-mono block">{b.product_sku}</span>
                  </td>
                  <td className="px-5 py-3.5 text-slate-500 font-mono text-[11px]">{b.manufacturing_date || 'N/A'}</td>
                  <td className="px-5 py-3.5 font-mono text-slate-800 dark:text-slate-200">{b.expiry_date}</td>
                  <td className="px-5 py-3.5 font-mono font-medium">
                    {b.days_until_expiry < 0 ? (
                      <span className="text-rose-600 dark:text-rose-400">Expired {Math.abs(b.days_until_expiry)}d ago</span>
                    ) : b.days_until_expiry <= 30 ? (
                      <span className="text-amber-600 dark:text-amber-400">{b.days_until_expiry} days left</span>
                    ) : (
                      <span className="text-emerald-600 dark:text-emerald-400">{b.days_until_expiry} days left</span>
                    )}
                  </td>
                  <td className="px-5 py-3.5 font-mono font-semibold text-slate-900 dark:text-white tabular-nums">
                    {b.current_quantity} <span className="text-xs font-normal text-slate-400 font-sans">/ {b.received_quantity}</span>
                  </td>
                  <td className="px-5 py-3.5">
                    {b.is_expired ? (
                      <Badge variant="danger" size="sm">EXPIRED</Badge>
                    ) : b.days_until_expiry <= 30 ? (
                      <Badge variant="warning" size="sm">EXPIRING</Badge>
                    ) : (
                      <Badge variant="success" size="sm">ACTIVE (FEFO)</Badge>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
