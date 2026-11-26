import React, { useState, useEffect } from 'react';
import { Boxes, Search, SlidersHorizontal, AlertTriangle, ArrowDownUp } from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';

export const Inventory = () => {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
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
      const res = await api.get(`/inventory/summary${search ? `?search=${encodeURIComponent(search)}` : ''}`);
      setItems(res.data);
    } catch (err) {
      console.error('Failed to load inventory summary:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, [search]);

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
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            Inventory & Stock Balances
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Real-time on-hand, available, and reserved balances across all catalog products.
          </p>
        </div>
      </div>

      <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl flex items-center gap-4">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by product name or SKU..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 focus:outline-none focus:border-brand-500"
          />
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-6 py-3.5">Product & SKU</th>
                <th className="px-6 py-3.5">Category</th>
                <th className="px-6 py-3.5">On Hand</th>
                <th className="px-6 py-3.5">Reserved</th>
                <th className="px-6 py-3.5">Available Balance</th>
                <th className="px-6 py-3.5">Stock Status</th>
                <th className="px-6 py-3.5">Asset Valuation</th>
                <th className="px-6 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {items.map((item) => (
                <tr key={item.product_id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition">
                  <td className="px-6 py-4">
                    <span className="font-bold text-slate-900 dark:text-white">{item.product_name}</span>
                    <span className="text-[10px] text-slate-400 font-mono block">{item.sku}</span>
                  </td>
                  <td className="px-6 py-4 text-slate-500">{item.category_name}</td>
                  <td className="px-6 py-4 font-semibold text-slate-700 dark:text-slate-300">
                    {item.quantity_on_hand} {item.unit}
                  </td>
                  <td className="px-6 py-4 text-slate-400">{item.quantity_reserved}</td>
                  <td className="px-6 py-4 font-extrabold text-sm text-slate-900 dark:text-white">
                    {item.quantity_available} {item.unit}
                  </td>
                  <td className="px-6 py-4">
                    {item.stock_status === 'out_of_stock' ? (
                      <Badge variant="danger" size="sm">Out of Stock</Badge>
                    ) : item.stock_status === 'low_stock' ? (
                      <Badge variant="warning" size="sm">Low Stock</Badge>
                    ) : (
                      <Badge variant="success" size="sm">Healthy</Badge>
                    )}
                  </td>
                  <td className="px-6 py-4 font-bold text-slate-900 dark:text-white">
                    ${item.inventory_valuation.toFixed(2)}
                  </td>
                  <td className="px-6 py-4 text-right">
                    <Button
                      variant="outline"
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
