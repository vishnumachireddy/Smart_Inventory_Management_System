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
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
          Immutable Stock Ledger History
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Complete audit trail of every stock change, sale allocation, purchase receipt, and manual adjustment.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-6 py-3.5">Timestamp</th>
                <th className="px-6 py-3.5">Product & SKU</th>
                <th className="px-6 py-3.5">Movement Type</th>
                <th className="px-6 py-3.5">Previous Balance</th>
                <th className="px-6 py-3.5">New Balance</th>
                <th className="px-6 py-3.5">Batch / Reference</th>
                <th className="px-6 py-3.5">Performed By</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {movements.map((m) => (
                <tr key={m.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition">
                  <td className="px-6 py-4 text-slate-500">
                    {new Date(m.created_at).toLocaleString()}
                  </td>
                  <td className="px-6 py-4">
                    <span className="font-bold text-slate-900 dark:text-white">{m.product_name}</span>
                    <span className="text-[10px] text-slate-400 font-mono block">{m.product_sku}</span>
                  </td>
                  <td className="px-6 py-4">{getMovementBadge(m.movement_type, m.quantity)}</td>
                  <td className="px-6 py-4 font-mono text-slate-500">{m.previous_quantity}</td>
                  <td className="px-6 py-4 font-mono font-bold text-slate-900 dark:text-white">
                    {m.new_quantity}
                  </td>
                  <td className="px-6 py-4">
                    <span className="font-mono text-slate-700 dark:text-slate-300 block">{m.reference_id || 'N/A'}</span>
                    <span className="text-[10px] text-slate-400">{m.notes}</span>
                  </td>
                  <td className="px-6 py-4 text-slate-600 dark:text-slate-400">{m.performed_by_name}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
