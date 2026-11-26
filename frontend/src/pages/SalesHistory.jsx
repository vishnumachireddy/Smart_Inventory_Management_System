import React, { useState, useEffect } from 'react';
import { Receipt, Search, RotateCcw, Eye } from 'lucide-react';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';

export const SalesHistory = () => {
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
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
          Sales & Invoicing History
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Historical sales invoices, gross margin analytics, and customer return refund processing.
        </p>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-6 py-3.5">Invoice #</th>
                <th className="px-6 py-3.5">Date & Time</th>
                <th className="px-6 py-3.5">Customer</th>
                <th className="px-6 py-3.5">Payment</th>
                <th className="px-6 py-3.5">Total Amount</th>
                <th className="px-6 py-3.5">Gross Profit</th>
                <th className="px-6 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {sales.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition">
                  <td className="px-6 py-4 font-mono font-bold text-slate-900 dark:text-white">
                    {s.invoice_number}
                  </td>
                  <td className="px-6 py-4 text-slate-500">
                    {new Date(s.created_at).toLocaleString()}
                  </td>
                  <td className="px-6 py-4 text-slate-700 dark:text-slate-300 font-medium">
                    {s.customer_name}
                  </td>
                  <td className="px-6 py-4">
                    <Badge variant={s.payment_status === 'refunded' ? 'danger' : 'primary'} size="sm">
                      {s.payment_method.toUpperCase()} • {s.payment_status.toUpperCase()}
                    </Badge>
                  </td>
                  <td className="px-6 py-4 font-extrabold text-sm text-slate-900 dark:text-white">
                    ${s.total_amount.toFixed(2)}
                  </td>
                  <td className="px-6 py-4 font-semibold text-emerald-600 dark:text-emerald-400">
                    +${s.gross_profit.toFixed(2)}
                  </td>
                  <td className="px-6 py-4 text-right">
                    {s.payment_status !== 'refunded' && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => {
                          setSelectedSale(s);
                          setIsReturnModalOpen(true);
                        }}
                      >
                        <RotateCcw className="w-3.5 h-3.5" />
                        Process Return
                      </Button>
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
            <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl text-xs space-y-1">
              <p><strong>Customer:</strong> {selectedSale.customer_name}</p>
              <p><strong>Original Total:</strong> ${selectedSale.total_amount.toFixed(2)}</p>
              <p><strong>Restock:</strong> Automatically returns quantities back to product inventory balance.</p>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">Return Reason *</label>
              <input
                type="text"
                required
                value={returnReason}
                onChange={(e) => setReturnReason(e.target.value)}
                placeholder="Product unopened, incorrect item purchased..."
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setIsReturnModalOpen(false)}>Cancel</Button>
              <Button type="submit" variant="danger">Confirm Refund & Restock</Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
