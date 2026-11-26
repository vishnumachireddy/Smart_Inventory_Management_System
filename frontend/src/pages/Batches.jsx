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
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            Batch & FEFO Expiry Tracking
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            First Expiry, First Out (FEFO) allocation engine. Batches with earliest expiry are prioritized in POS checkout.
          </p>
        </div>

        {/* Filter buttons */}
        <div className="flex items-center gap-2">
          <button
            onClick={() => setFilter('')}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
              filter === '' ? 'bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
            }`}
          >
            All Batches
          </button>
          <button
            onClick={() => setFilter('expiring_soon')}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
              filter === 'expiring_soon' ? 'bg-amber-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
            }`}
          >
            Near Expiry (&lt;30d)
          </button>
          <button
            onClick={() => setFilter('expired')}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition ${
              filter === 'expired' ? 'bg-rose-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300'
            }`}
          >
            Expired
          </button>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-6 py-3.5">Batch Number</th>
                <th className="px-6 py-3.5">Product & SKU</th>
                <th className="px-6 py-3.5">Manufacturing Date</th>
                <th className="px-6 py-3.5">Expiry Date</th>
                <th className="px-6 py-3.5">Days Left</th>
                <th className="px-6 py-3.5">Current Stock</th>
                <th className="px-6 py-3.5">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {batches.map((b) => (
                <tr key={b.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition">
                  <td className="px-6 py-4 font-mono font-bold text-slate-900 dark:text-white">
                    {b.batch_number}
                  </td>
                  <td className="px-6 py-4">
                    <span className="font-bold text-slate-800 dark:text-slate-200">{b.product_name}</span>
                    <span className="text-[10px] text-slate-400 font-mono block">{b.product_sku}</span>
                  </td>
                  <td className="px-6 py-4 text-slate-500">{b.manufacturing_date || 'N/A'}</td>
                  <td className="px-6 py-4 font-semibold text-slate-800 dark:text-slate-200">{b.expiry_date}</td>
                  <td className="px-6 py-4 font-bold">
                    {b.days_until_expiry < 0 ? (
                      <span className="text-rose-600 dark:text-rose-400">Expired {Math.abs(b.days_until_expiry)}d ago</span>
                    ) : b.days_until_expiry <= 30 ? (
                      <span className="text-amber-600 dark:text-amber-400">{b.days_until_expiry} days left</span>
                    ) : (
                      <span className="text-emerald-600 dark:text-emerald-400">{b.days_until_expiry} days left</span>
                    )}
                  </td>
                  <td className="px-6 py-4 font-extrabold text-sm text-slate-900 dark:text-white">
                    {b.current_quantity} <span className="text-xs font-normal text-slate-400">/ {b.received_quantity}</span>
                  </td>
                  <td className="px-6 py-4">
                    {b.is_expired ? (
                      <Badge variant="danger" size="sm">EXPIRED</Badge>
                    ) : b.days_until_expiry <= 30 ? (
                      <Badge variant="warning" size="sm">EXPIRING SOON</Badge>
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
