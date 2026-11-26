import React, { useState, useEffect } from 'react';
import { ShoppingCart, Plus, CheckCircle, PackageCheck, AlertCircle } from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';

export const Purchases = () => {
  const [orders, setOrders] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isReceiveModalOpen, setIsReceiveModalOpen] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);

  const [newPOData, setNewPOData] = useState({
    supplier_id: '',
    expected_delivery_date: '',
    notes: '',
    items: [{ product_id: '', quantity_ordered: 50, unit_cost: 2.0 }],
  });

  const [receiptData, setReceiptData] = useState({
    batch_number: '',
    expiry_date: '',
    quantity_received: 0,
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const [oRes, sRes, pRes] = await Promise.all([
        api.get('/purchases/orders'),
        api.get('/suppliers'),
        api.get('/products'),
      ]);
      setOrders(oRes.data);
      setSuppliers(sRes.data);
      setProducts(pRes.data);
    } catch (err) {
      console.error('Failed to load purchase orders:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreatePO = async (e) => {
    e.preventDefault();
    try {
      await api.post('/purchases/orders', {
        supplier_id: parseInt(newPOData.supplier_id),
        expected_delivery_date: newPOData.expected_delivery_date || null,
        notes: newPOData.notes,
        items: newPOData.items.map((i) => ({
          product_id: parseInt(i.product_id),
          quantity_ordered: parseInt(i.quantity_ordered),
          unit_cost: parseFloat(i.unit_cost),
          tax_rate: 8.0,
        })),
      });
      setIsCreateModalOpen(false);
      fetchData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to create purchase order.');
    }
  };

  const handleReceiveGoods = async (e) => {
    e.preventDefault();
    try {
      const firstItem = selectedPO.items[0];
      await api.post('/purchases/receive', {
        purchase_order_id: selectedPO.id,
        items: [
          {
            purchase_order_item_id: firstItem.id,
            product_id: firstItem.product_id,
            quantity_received: parseInt(receiptData.quantity_received),
            batch_number: receiptData.batch_number,
            expiry_date: receiptData.expiry_date,
            unit_cost: firstItem.unit_cost,
          },
        ],
      });
      setIsReceiveModalOpen(false);
      fetchData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to receive goods.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            Purchase Orders & Inbound Goods
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Procurement workflow: PO generation, delivery verification, and automatic stock batch intake.
          </p>
        </div>
        <Button onClick={() => setIsCreateModalOpen(true)} icon={Plus}>
          Create Purchase Order
        </Button>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-6 py-3.5">PO Number</th>
                <th className="px-6 py-3.5">Supplier</th>
                <th className="px-6 py-3.5">Created Date</th>
                <th className="px-6 py-3.5">Expected Delivery</th>
                <th className="px-6 py-3.5">Total Amount</th>
                <th className="px-6 py-3.5">Status</th>
                <th className="px-6 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {orders.map((po) => (
                <tr key={po.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition">
                  <td className="px-6 py-4 font-mono font-bold text-slate-900 dark:text-white">
                    {po.po_number}
                  </td>
                  <td className="px-6 py-4 font-semibold text-slate-700 dark:text-slate-300">
                    {po.supplier_name}
                  </td>
                  <td className="px-6 py-4 text-slate-500">
                    {new Date(po.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-6 py-4 text-slate-500">{po.expected_delivery_date || 'Standard'}</td>
                  <td className="px-6 py-4 font-extrabold text-sm text-slate-900 dark:text-white">
                    ${po.total_amount.toFixed(2)}
                  </td>
                  <td className="px-6 py-4">
                    {po.status === 'received' ? (
                      <Badge variant="success" size="sm">RECEIVED</Badge>
                    ) : po.status === 'partially_received' ? (
                      <Badge variant="warning" size="sm">PARTIAL</Badge>
                    ) : (
                      <Badge variant="primary" size="sm">PENDING DELIVERY</Badge>
                    )}
                  </td>
                  <td className="px-6 py-4 text-right">
                    {po.status !== 'received' && (
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => {
                          setSelectedPO(po);
                          setReceiptData({
                            batch_number: `B-${po.po_number.slice(-4)}-${Date.now().toString().slice(-4)}`,
                            expiry_date: new Date(Date.now() + 180 * 86400000).toISOString().split('T')[0],
                            quantity_received: po.items[0]?.quantity_ordered || 50,
                          });
                          setIsReceiveModalOpen(true);
                        }}
                      >
                        <PackageCheck className="w-3.5 h-3.5" />
                        Receive Goods
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create PO Modal */}
      <Modal isOpen={isCreateModalOpen} onClose={() => setIsCreateModalOpen(false)} title="Issue New Purchase Order" maxWidth="max-w-2xl">
        <form onSubmit={handleCreatePO} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Select Supplier *</label>
            <select
              required
              value={newPOData.supplier_id}
              onChange={(e) => setNewPOData({ ...newPOData, supplier_id: e.target.value })}
              className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
            >
              <option value="">Select Supplier</option>
              {suppliers.map((s) => (
                <option key={s.id} value={s.id}>{s.name}</option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Product *</label>
              <select
                required
                value={newPOData.items[0].product_id}
                onChange={(e) => {
                  const pid = e.target.value;
                  const prod = products.find((p) => p.id === parseInt(pid));
                  const updated = [...newPOData.items];
                  updated[0] = {
                    ...updated[0],
                    product_id: pid,
                    unit_cost: prod ? prod.purchase_price : 2.0,
                  };
                  setNewPOData({ ...newPOData, items: updated });
                }}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              >
                <option value="">Select Product</option>
                {products.map((p) => (
                  <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Order Quantity *</label>
              <input
                type="number"
                required
                value={newPOData.items[0].quantity_ordered}
                onChange={(e) => {
                  const updated = [...newPOData.items];
                  updated[0].quantity_ordered = e.target.value;
                  setNewPOData({ ...newPOData, items: updated });
                }}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setIsCreateModalOpen(false)}>Cancel</Button>
            <Button type="submit">Submit Purchase Order</Button>
          </div>
        </form>
      </Modal>

      {/* Receive Goods Modal */}
      {selectedPO && (
        <Modal isOpen={isReceiveModalOpen} onClose={() => setIsReceiveModalOpen(false)} title={`Receive Goods against ${selectedPO.po_number}`}>
          <form onSubmit={handleReceiveGoods} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Quantity Received</label>
              <input
                type="number"
                required
                value={receiptData.quantity_received}
                onChange={(e) => setReceiptData({ ...receiptData, quantity_received: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Assign Batch Number *</label>
              <input
                type="text"
                required
                value={receiptData.batch_number}
                onChange={(e) => setReceiptData({ ...receiptData, batch_number: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Batch Expiry Date *</label>
              <input
                type="date"
                required
                value={receiptData.expiry_date}
                onChange={(e) => setReceiptData({ ...receiptData, expiry_date: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setIsReceiveModalOpen(false)}>Cancel</Button>
              <Button type="submit">Intake Stock & Update Ledger</Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
