import React, { useState, useEffect } from 'react';
import { Boxes, Search, SlidersHorizontal, AlertTriangle, ArrowDownUp } from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';
import { useAuth } from '../context/AuthContext';
import { useDebounce } from '../hooks/useDebounce';

export const Inventory = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'manager';
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 350);
  const [loading, setLoading] = useState(true);
  const [isAdjustModalOpen, setIsAdjustModalOpen] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState(null);

  const [adjustData, setAdjustData] = useState({
    product_id: '',
    adjustment_type: 'adjustment',
    quantity: '',
    reason: '',
    notes: '',
  });

  const fetchSummary = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/inventory/summary${debouncedSearch ? `?search=${encodeURIComponent(debouncedSearch)}` : ''}`);
      setItems(res.data);
    } catch (err) {
      console.error('Failed to load inventory summary:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, [debouncedSearch]);

  const handleAdjustSubmit = async (e) => {
    e.preventDefault();
    try {
      await api.post('/inventory/adjust', {
        product_id: selectedProduct.product_id,
        adjustment_type: adjustData.adjustment_type,
        quantity: parseInt(adjustData.quantity),
        reason: adjustData.reason,
        notes: adjustData.notes,
      });
      setIsAdjustModalOpen(false);
      fetchSummary();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to adjust stock balance.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Inventory & Stock Balances
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Real-time on-hand, available, and reserved balances across all catalog products.
          </p>
        </div>
      </div>

      <div className="p-3 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl flex items-center gap-3 shadow-subtle">
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by product name or SKU..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] focus:border-slate-400 dark:focus:border-white/[0.2] focus:bg-white dark:focus:bg-obsidian-900 focus:outline-none transition text-slate-900 dark:text-white"
          />
        </div>
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Product & SKU</th>
                <th className="px-5 py-3">Category</th>
                <th className="px-5 py-3">On Hand</th>
                <th className="px-5 py-3">Reserved</th>
                <th className="px-5 py-3">Available Balance</th>
                <th className="px-5 py-3">Stock Status</th>
                <th className="px-5 py-3">Asset Valuation</th>
                {canManage && <th className="px-5 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {items.map((item) => (
                <tr key={item.product_id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <td className="px-5 py-3.5">
                    <span className="font-semibold text-slate-900 dark:text-white">{item.product_name}</span>
                    <span className="text-[10px] text-slate-400 font-mono block">{item.sku}</span>
                  </td>
                  <td className="px-5 py-3.5 text-slate-500">{item.category_name}</td>
                  <td className="px-5 py-3.5 font-mono text-slate-700 dark:text-slate-300">
                    {item.quantity_on_hand} {item.unit}
                  </td>
                  <td className="px-5 py-3.5 text-slate-400 font-mono">{item.quantity_reserved}</td>
                  <td className="px-5 py-3.5 font-bold font-mono text-sm text-slate-900 dark:text-white tabular-nums">
                    {item.quantity_available} {item.unit}
                  </td>
                  <td className="px-5 py-3.5">
                    {item.stock_status === 'out_of_stock' ? (
                      <Badge variant="danger" size="sm">Out of Stock</Badge>
                    ) : item.stock_status === 'low_stock' ? (
                      <Badge variant="warning" size="sm">Low Stock</Badge>
                    ) : (
                      <Badge variant="success" size="sm">Healthy</Badge>
                    )}
                  </td>
                  <td className="px-5 py-3.5 font-mono font-semibold text-slate-900 dark:text-white tabular-nums">
                    ${item.inventory_valuation.toFixed(2)}
                  </td>
                  {canManage && (
                    <td className="px-5 py-3.5 text-right">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => {
                          setSelectedProduct(item);
                          setAdjustData({
                            product_id: item.product_id,
                            adjustment_type: 'adjustment',
                            quantity: '',
                            reason: '',
                            notes: '',
                          });
                          setIsAdjustModalOpen(true);
                        }}
                      >
                        <ArrowDownUp className="w-3.5 h-3.5" />
                        Adjust
                      </Button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Adjust Stock Modal */}
      {selectedProduct && (
        <Modal
          isOpen={isAdjustModalOpen}
          onClose={() => setIsAdjustModalOpen(false)}
          title={`Stock Adjustment: ${selectedProduct.product_name}`}
        >
          <form onSubmit={handleAdjustSubmit} className="space-y-4">
            <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl text-xs space-y-1">
              <p><strong className="text-slate-600 dark:text-slate-400">Current On-Hand:</strong> {selectedProduct.quantity_on_hand} {selectedProduct.unit}</p>
              <p><strong className="text-slate-600 dark:text-slate-400">Available:</strong> {selectedProduct.quantity_available} {selectedProduct.unit}</p>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">Adjustment Type</label>
              <select
                value={adjustData.adjustment_type}
                onChange={(e) => setAdjustData({ ...adjustData, adjustment_type: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              >
                <option value="adjustment">Stock Count Adjustment</option>
                <option value="damage">Damaged Goods / Spoilage</option>
                <option value="return">Customer Return Restock</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">
                Quantity Delta (e.g. +10 to add stock, -5 to decrease) *
              </label>
              <input
                type="number"
                required
                value={adjustData.quantity}
                onChange={(e) => setAdjustData({ ...adjustData, quantity: e.target.value })}
                placeholder="-3 or +15"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-mono"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold mb-1">Reason *</label>
              <input
                type="text"
                required
                value={adjustData.reason}
                onChange={(e) => setAdjustData({ ...adjustData, reason: e.target.value })}
                placeholder="Physical audit discrepancy, carton damaged in transit..."
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setIsAdjustModalOpen(false)}>Cancel</Button>
              <Button type="submit">Commit Adjustment</Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
