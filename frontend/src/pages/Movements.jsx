import React, { useState, useEffect } from 'react';
import { History, Search, ArrowUpRight, ArrowDownLeft, RefreshCw } from 'lucide-react';
import api from '../services/api';
import { Card, Badge } from '../components/common/UIComponents';

export const Movements = () => {
  const [movements, setMovements] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchMovements = async () => {
      try {
        const res = await api.get('/inventory/movements?limit=100');
        setMovements(res.data);
      } catch (err) {
        console.error('Failed to load stock movements:', err);
      } finally {
        setLoading(false);
      }
    };
    fetchMovements();
  }, []);

  const getMovementBadge = (type, qty) => {
    switch (type) {
      case 'purchase':
      case 'stock_in':
        return <Badge variant="success" size="sm">STOCK IN (+{qty})</Badge>;
      case 'sale':
        return <Badge variant="primary" size="sm">SALE ({qty})</Badge>;
      case 'damage':
        return <Badge variant="danger" size="sm">DAMAGE ({qty})</Badge>;
      case 'return':
        return <Badge variant="warning" size="sm">RETURN (+{qty})</Badge>;
      default:
        return <Badge variant="default" size="sm">{type.toUpperCase()} ({qty > 0 ? `+${qty}` : qty})</Badge>;
    }
  };

  return (
    <div className="space-y-6">
      <div className="pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
          Immutable Stock Ledger History
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Complete audit trail of every stock change, sale allocation, purchase receipt, and manual adjustment.
        </p>
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Timestamp</th>
                <th className="px-5 py-3">Product & SKU</th>
                <th className="px-5 py-3">Movement Type</th>
                <th className="px-5 py-3">Previous</th>
                <th className="px-5 py-3">New Balance</th>
                <th className="px-5 py-3">Batch / Reference</th>
                <th className="px-5 py-3">Performed By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {movements.map((m) => (
                <tr key={m.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <td className="px-5 py-3.5 text-slate-500 font-mono text-[11px]">
                    {new Date(m.created_at).toLocaleString()}
                  </td>
                  <td className="px-5 py-3.5">
                    <span className="font-semibold text-slate-900 dark:text-white">{m.product_name}</span>
                    <span className="text-[10px] text-slate-400 font-mono block">{m.product_sku}</span>
                  </td>
                  <td className="px-5 py-3.5">{getMovementBadge(m.movement_type, m.quantity)}</td>
                  <td className="px-5 py-3.5 font-mono text-slate-500 tabular-nums">{m.previous_quantity}</td>
                  <td className="px-5 py-3.5 font-mono font-semibold text-slate-900 dark:text-white tabular-nums">
                    {m.new_quantity}
                  </td>
                  <td className="px-5 py-3.5 font-mono text-[11px]">
                    <span className="text-slate-700 dark:text-slate-300 block">{m.reference_id || 'N/A'}</span>
                    <span className="text-[10px] text-slate-400">{m.notes}</span>
                  </td>
                  <td className="px-5 py-3.5 text-slate-600 dark:text-slate-400 font-mono text-[11px]">
                    {m.performed_by_name}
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
