import React, { useState, useEffect } from 'react';
import { Receipt, Search, RotateCcw, Eye, ArrowRight } from 'lucide-react';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';
import { useAuth } from '../context/AuthContext';

export const SalesHistory = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'manager';
  const [sales, setSales] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedSale, setSelectedSale] = useState(null);
  const [isReturnModalOpen, setIsReturnModalOpen] = useState(false);
  const [returnReason, setReturnReason] = useState('');

  const fetchSales = async () => {
    setLoading(true);
    try {
      const res = await api.get('/sales?limit=50');
      setSales(res.data);
    } catch (err) {
      console.error('Failed to load sales history:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSales();
  }, []);

  const handleReturnSubmit = async (e) => {
    e.preventDefault();
    try {
      await api.post('/sales/returns', {
        sale_id: selectedSale.id,
        return_reason: returnReason,
        refund_amount: selectedSale.total_amount,
        items_to_restock: selectedSale.items.map((i) => ({
          product_id: i.product_id,
          quantity: i.quantity,
        })),
      });
      setIsReturnModalOpen(false);
      setReturnReason('');
      fetchSales();
    } catch (err) {
      alert(err.response?.data?.detail || 'Return processing failed.');
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Sales & Invoicing History
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Historical point-of-sale invoices, gross margin analytics, and customer return refund processing.
          </p>
        </div>
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Invoice #</th>
                <th className="px-5 py-3">Timestamp</th>
                <th className="px-5 py-3">Customer</th>
                <th className="px-5 py-3">Payment</th>
                <th className="px-5 py-3">Total Amount</th>
                <th className="px-5 py-3">Gross Profit</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {sales.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <td className="px-5 py-3.5 font-mono font-semibold text-slate-900 dark:text-white">
                    {s.invoice_number}
                  </td>
                  <td className="px-5 py-3.5 text-slate-500 dark:text-slate-400 font-mono text-[11px]">
                    {new Date(s.created_at).toLocaleString()}
                  </td>
                  <td className="px-5 py-3.5 text-slate-700 dark:text-slate-300 font-medium">
                    {s.customer_name || 'Walk-in'}
                  </td>
                  <td className="px-5 py-3.5">
                    <Badge variant={s.payment_status === 'refunded' ? 'danger' : 'neutral'} size="sm">
                      {s.payment_method.toUpperCase()} • {s.payment_status.toUpperCase()}
                    </Badge>
                  </td>
                  <td className="px-5 py-3.5 font-mono font-bold text-slate-900 dark:text-white tabular-nums">
                    ${s.total_amount.toFixed(2)}
                  </td>
                  <td className="px-5 py-3.5 font-mono font-medium text-emerald-600 dark:text-emerald-400 tabular-nums">
                    +${s.gross_profit.toFixed(2)}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    {s.payment_status !== 'refunded' && canManage && (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setSelectedSale(s);
                          setIsReturnModalOpen(true);
                        }}
                      >
                        <RotateCcw className="w-3 h-3 mr-1" />
                        Return
                      </Button>
                    )}
                    {s.payment_status !== 'refunded' && !canManage && (
                      <span className="text-[11px] font-mono text-slate-400">View Only</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {selectedSale && (
        <Modal
          isOpen={isReturnModalOpen}
          onClose={() => setIsReturnModalOpen(false)}
          title={`Process Return for Invoice ${selectedSale.invoice_number}`}
        >
          <form onSubmit={handleReturnSubmit} className="space-y-4">
            <div className="p-3 bg-slate-50 dark:bg-obsidian-850 rounded-lg text-xs space-y-1 font-mono">
              <p><strong>Customer:</strong> {selectedSale.customer_name}</p>
              <p><strong>Original Total:</strong> ${selectedSale.total_amount.toFixed(2)}</p>
              <p className="text-slate-400">Restock will automatically allocate quantities back to inventory.</p>
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Return Reason *</label>
              <textarea
                required
                value={returnReason}
                onChange={(e) => setReturnReason(e.target.value)}
                placeholder="State reason for customer return..."
                className="w-full px-3 py-2 text-xs rounded-lg border border-slate-200 dark:border-white/[0.08] bg-white dark:bg-obsidian-900 focus:outline-none"
                rows={3}
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" size="sm" onClick={() => setIsReturnModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="danger" size="sm">
                Confirm Refund & Restock
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
