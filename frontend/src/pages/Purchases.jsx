import React, { useState, useEffect } from 'react';
import {
  ShoppingCart,
  Plus,
  CheckCircle,
  PackageCheck,
  AlertCircle,
  Trash2,
  Calendar,
  Building2,
  Clock,
  ArrowRight,
  Info,
} from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';
import { useAuth } from '../context/AuthContext';
import { Link } from 'react-router-dom';

export const Purchases = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'manager';
  const [orders, setOrders] = useState([]);
  const [suppliers, setSuppliers] = useState([]);
  const [products, setProducts] = useState([]);
  const [loading, setLoading] = useState(true);

  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isReceiveModalOpen, setIsReceiveModalOpen] = useState(false);
  const [selectedPO, setSelectedPO] = useState(null);
  const [submittingPO, setSubmittingPO] = useState(false);
  const [submittingReceive, setSubmittingReceive] = useState(false);

  // Supplier-specific products for PO creation
  const [supplierProducts, setSupplierProducts] = useState([]);
  const [loadingSupplierProducts, setLoadingSupplierProducts] = useState(false);
  const [isQuickLinkOpen, setIsQuickLinkOpen] = useState(false);
  const [quickLinkData, setQuickLinkData] = useState({
    product_id: '',
    supplier_product_code: '',
    purchase_price: '',
    lead_time_days: 7,
    minimum_order_quantity: 1,
    is_preferred: false,
  });

  const [newPOData, setNewPOData] = useState({
    supplier_id: '',
    expected_delivery_date: '',
    notes: '',
    items: [
      { product_id: '', quantity_ordered: 50, unit_cost: 0.0, lead_time_days: 7, moq: 1 }
    ],
  });

  const [receiptData, setReceiptData] = useState({
    batch_number: '',
    expiry_date: '',
    quantity_received: 0,
  });

  const fetchData = async () => {
    setLoading(true);
    try {
      const [oRes, sRes] = await Promise.all([
        api.get('/purchases/orders'),
        api.get('/suppliers'),
      ]);
      setOrders(oRes.data);
      setSuppliers(sRes.data);
    } catch (err) {
      console.error('Failed to load purchase orders:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleOpenCreateModal = () => {
    setIsCreateModalOpen(true);
    if (products.length === 0) {
      api.get('/products').then((res) => setProducts(res.data)).catch(() => {});
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleSupplierChange = async (supplierId) => {
    setIsQuickLinkOpen(false);
    if (!supplierId) {
      setNewPOData({
        ...newPOData,
        supplier_id: '',
        expected_delivery_date: '',
        items: [{ product_id: '', quantity_ordered: 1, unit_cost: 0.0, lead_time_days: 7, moq: 1 }],
      });
      setSupplierProducts([]);
      return;
    }

    setLoadingSupplierProducts(true);
    try {
      const res = await api.get(`/suppliers/${supplierId}/products`);
      setSupplierProducts(res.data);

      if (res.data.length > 0) {
        const first = res.data[0];
        const estDelivery = new Date(Date.now() + first.lead_time_days * 86400000).toISOString().split('T')[0];
        setNewPOData({
          ...newPOData,
          supplier_id: supplierId,
          expected_delivery_date: estDelivery,
          items: [
            {
              product_id: first.product_id.toString(),
              quantity_ordered: first.minimum_order_quantity || 1,
              unit_cost: first.purchase_price,
              lead_time_days: first.lead_time_days,
              moq: first.minimum_order_quantity,
            },
          ],
        });
      } else {
        setNewPOData({
          ...newPOData,
          supplier_id: supplierId,
          expected_delivery_date: '',
          items: [{ product_id: '', quantity_ordered: 1, unit_cost: 0.0, lead_time_days: 7, moq: 1 }],
        });
      }
    } catch (err) {
      console.error('Failed to load supplier products:', err);
    } finally {
      setLoadingSupplierProducts(false);
    }
  };

  const handleProductSelect = (index, productId) => {
    const sp = supplierProducts.find((p) => p.product_id === parseInt(productId));
    const updated = [...newPOData.items];
    if (sp) {
      updated[index] = {
        ...updated[index],
        product_id: productId,
        unit_cost: sp.purchase_price,
        quantity_ordered: Math.max(updated[index].quantity_ordered || 0, sp.minimum_order_quantity || 1),
        lead_time_days: sp.lead_time_days,
        moq: sp.minimum_order_quantity,
      };
      if (index === 0) {
        const estDelivery = new Date(Date.now() + sp.lead_time_days * 86400000).toISOString().split('T')[0];
        setNewPOData({ ...newPOData, expected_delivery_date: estDelivery, items: updated });
        return;
      }
    } else {
      updated[index] = { ...updated[index], product_id: productId };
    }
    setNewPOData({ ...newPOData, items: updated });
  };

  const handleAddItem = () => {
    if (supplierProducts.length === 0) return;
    const first = supplierProducts[0];
    setNewPOData({
      ...newPOData,
      items: [
        ...newPOData.items,
        {
          product_id: first.product_id.toString(),
          quantity_ordered: first.minimum_order_quantity || 1,
          unit_cost: first.purchase_price,
          lead_time_days: first.lead_time_days,
          moq: first.minimum_order_quantity,
        },
      ],
    });
  };

  const handleRemoveItem = (index) => {
    if (newPOData.items.length <= 1) return;
    const updated = newPOData.items.filter((_, i) => i !== index);
    setNewPOData({ ...newPOData, items: updated });
  };

  const handleQuickLinkProduct = async (e) => {
    e.preventDefault();
    if (!newPOData.supplier_id || !quickLinkData.product_id) return;
    try {
      const prod = products.find((p) => p.id === parseInt(quickLinkData.product_id));
      const res = await api.post(`/suppliers/${newPOData.supplier_id}/products`, {
        product_id: parseInt(quickLinkData.product_id),
        supplier_product_code: quickLinkData.supplier_product_code || (prod ? `SUP-${prod.sku}` : null),
        purchase_price: parseFloat(quickLinkData.purchase_price) || (prod ? prod.purchase_price : 0.0),
        lead_time_days: parseInt(quickLinkData.lead_time_days) || 7,
        minimum_order_quantity: parseInt(quickLinkData.minimum_order_quantity) || 1,
        is_preferred: Boolean(quickLinkData.is_preferred),
      });

      const spList = await api.get(`/suppliers/${newPOData.supplier_id}/products`);
      setSupplierProducts(spList.data);
      setIsQuickLinkOpen(false);

      const estDelivery = new Date(Date.now() + res.data.lead_time_days * 86400000).toISOString().split('T')[0];
      setNewPOData({
        ...newPOData,
        expected_delivery_date: estDelivery,
        items: [
          {
            product_id: res.data.product_id.toString(),
            quantity_ordered: res.data.minimum_order_quantity || 1,
            unit_cost: res.data.purchase_price,
            lead_time_days: res.data.lead_time_days,
            moq: res.data.minimum_order_quantity,
          },
        ],
      });
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to link product to supplier.');
    }
  };

  const calculateSubtotal = () => {
    return newPOData.items.reduce((sum, item) => {
      const qty = parseFloat(item.quantity_ordered) || 0;
      const cost = parseFloat(item.unit_cost) || 0;
      return sum + qty * cost;
    }, 0);
  };

  const handleCreatePO = async (e) => {
    e.preventDefault();
    if (!newPOData.supplier_id) {
      alert('Please select a wholesale supplier.');
      return;
    }
    const validItems = newPOData.items.filter((i) => i.product_id);
    if (validItems.length === 0) {
      alert('Please select at least one product for this purchase order.');
      return;
    }
    setSubmittingPO(true);
    try {
      const res = await api.post('/purchases/orders', {
        supplier_id: parseInt(newPOData.supplier_id),
        expected_delivery_date: newPOData.expected_delivery_date || null,
        notes: newPOData.notes,
        items: validItems.map((i) => ({
          product_id: parseInt(i.product_id),
          quantity_ordered: parseInt(i.quantity_ordered),
          unit_cost: parseFloat(i.unit_cost),
          tax_rate: 8.0,
        })),
      });
      setIsCreateModalOpen(false);
      setOrders((prev) => [res.data, ...prev]);
      fetchData();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to create purchase order.');
    } finally {
      setSubmittingPO(false);
    }
  };

  const handleReceiveGoods = async (e) => {
    e.preventDefault();
    setSubmittingReceive(true);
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
    } finally {
      setSubmittingReceive(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Purchase Orders & Inbound Goods
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Procurement workflow: PO generation, delivery verification, and automatic stock batch intake.
          </p>
        </div>
        {canManage && (
          <Button onClick={handleOpenCreateModal} icon={Plus}>
            Create Purchase Order
          </Button>
        )}
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">PO Number</th>
                <th className="px-5 py-3">Supplier</th>
                <th className="px-5 py-3">Created Date</th>
                <th className="px-5 py-3">Expected Delivery</th>
                <th className="px-5 py-3">Total Amount</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {orders.map((po) => (
                <tr key={po.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                  <td className="px-5 py-3.5 font-mono font-semibold text-slate-900 dark:text-white">
                    {po.po_number}
                  </td>
                  <td className="px-5 py-3.5 font-medium text-slate-800 dark:text-slate-200">
                    {po.supplier_name}
                  </td>
                  <td className="px-5 py-3.5 text-slate-500 font-mono text-[11px]">
                    {new Date(po.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-5 py-3.5 text-slate-500 font-mono text-[11px]">{po.expected_delivery_date || 'Standard'}</td>
                  <td className="px-5 py-3.5 font-mono font-bold text-slate-900 dark:text-white tabular-nums">
                    ${po.total_amount.toFixed(2)}
                  </td>
                  <td className="px-5 py-3.5">
                    {po.status === 'received' ? (
                      <Badge variant="success" size="sm">RECEIVED</Badge>
                    ) : po.status === 'partially_received' ? (
                      <Badge variant="info" size="sm">PARTIAL</Badge>
                    ) : (
                      <Badge variant="warning" size="sm">PENDING DELIVERY</Badge>
                    )}
                  </td>
                  <td className="px-5 py-3.5 text-right">
                    {po.status !== 'received' && canManage && (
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
                    {po.status !== 'received' && !canManage && (
                      <span className="text-[11px] font-mono text-slate-400">View Only</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create PO Modal */}
      <Modal isOpen={isCreateModalOpen} onClose={() => setIsCreateModalOpen(false)} title="Issue New Purchase Order" maxWidth="max-w-3xl">
        <form onSubmit={handleCreatePO} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1">Select Supplier *</label>
            <select
              required
              value={newPOData.supplier_id}
              onChange={(e) => handleSupplierChange(e.target.value)}
              className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-semibold text-slate-800 dark:text-slate-100"
            >
              <option value="">Select Wholesale Supplier...</option>
              {suppliers.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.contact_person || 'Vendor'}) • {s.status.toUpperCase()}
                </option>
              ))}
            </select>
          </div>

          {!newPOData.supplier_id ? (
            <div className="p-8 text-center text-slate-400 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-dashed border-slate-200 dark:border-slate-800">
              <Building2 className="w-8 h-8 mx-auto text-slate-300 dark:text-slate-600 mb-1" />
              <p className="text-xs font-medium">Select a wholesale vendor above to retrieve their linked product catalogue and negotiated purchase prices.</p>
            </div>
          ) : loadingSupplierProducts ? (
            <div className="py-8 flex justify-center">
              <div className="w-6 h-6 border-2 border-brand-600 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : supplierProducts.length === 0 ? (
            <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-900 space-y-3">
              <div className="flex items-start gap-2.5 text-amber-800 dark:text-amber-300 text-xs">
                <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-amber-600" />
                <div>
                  <span className="font-bold">This supplier has no linked products yet.</span>
                  <p className="mt-0.5 text-[11px] text-amber-700 dark:text-amber-400">
                    Add products from the supplier profile or product catalogue before creating an order.
                  </p>
                </div>
              </div>

              {!isQuickLinkOpen ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setIsQuickLinkOpen(true)}
                  icon={Plus}
                >
                  Link a Product to this Supplier Now
                </Button>
              ) : (
                <div className="p-3 bg-white dark:bg-slate-900 rounded-xl border border-amber-200 dark:border-amber-800 space-y-3 text-xs">
                  <div className="flex items-center justify-between font-bold text-slate-800 dark:text-slate-200">
                    <span>Quick-Link Catalogue Product</span>
                    <button type="button" onClick={() => setIsQuickLinkOpen(false)} className="text-slate-400 hover:text-slate-600">Cancel</button>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold mb-1">Select Product *</label>
                    <select
                      value={quickLinkData.product_id}
                      onChange={(e) => {
                        const pid = e.target.value;
                        const prod = products.find((p) => p.id === parseInt(pid));
                        setQuickLinkData({
                          ...quickLinkData,
                          product_id: pid,
                          purchase_price: prod ? prod.purchase_price : '',
                          supplier_product_code: prod ? `SUP-${prod.sku}` : '',
                        });
                      }}
                      className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                    >
                      <option value="">Choose catalogue product...</option>
                      {products.map((p) => (
                        <option key={p.id} value={p.id}>{p.name} ({p.sku})</option>
                      ))}
                    </select>
                  </div>
                  <div className="grid grid-cols-3 gap-2">
                    <div>
                      <label className="block text-[10px] font-semibold mb-1">Purchase Price ($)</label>
                      <input
                        type="number"
                        step="0.01"
                        value={quickLinkData.purchase_price}
                        onChange={(e) => setQuickLinkData({ ...quickLinkData, purchase_price: e.target.value })}
                        className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-bold"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-semibold mb-1">Lead Time (Days)</label>
                      <input
                        type="number"
                        value={quickLinkData.lead_time_days}
                        onChange={(e) => setQuickLinkData({ ...quickLinkData, lead_time_days: e.target.value })}
                        className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] font-semibold mb-1">Min Order Qty</label>
                      <input
                        type="number"
                        value={quickLinkData.minimum_order_quantity}
                        onChange={(e) => setQuickLinkData({ ...quickLinkData, minimum_order_quantity: e.target.value })}
                        className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                      />
                    </div>
                  </div>
                  <div className="flex justify-end pt-1">
                    <Button type="button" size="sm" onClick={handleQuickLinkProduct}>
                      Link Product & Add to PO
                    </Button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs">
                <span className="font-bold text-slate-700 dark:text-slate-300 uppercase tracking-wider text-[11px]">
                  Supplier Catalogue Items ({supplierProducts.length} available)
                </span>
                <Button type="button" variant="outline" size="sm" onClick={handleAddItem} icon={Plus}>
                  Add Another Item
                </Button>
              </div>

              <div className="space-y-2.5">
                {newPOData.items.map((item, idx) => {
                  const sp = supplierProducts.find((p) => p.product_id === parseInt(item.product_id));
                  const lineTotal = (parseFloat(item.quantity_ordered) || 0) * (parseFloat(item.unit_cost) || 0);
                  return (
                    <div
                      key={idx}
                      className="p-3 bg-slate-50 dark:bg-slate-800/60 rounded-xl border border-slate-200 dark:border-slate-700/80 space-y-2 text-xs"
                    >
                      <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 items-end">
                        <div className="sm:col-span-5">
                          <label className="block text-[11px] font-semibold mb-1">Product *</label>
                          <select
                            required
                            value={item.product_id}
                            onChange={(e) => handleProductSelect(idx, e.target.value)}
                            className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-medium"
                          >
                            <option value="">Select from supplier catalogue...</option>
                            {supplierProducts.map((p) => (
                              <option key={p.product_id} value={p.product_id}>
                                {p.product_name} ({p.product_sku}) • ${p.purchase_price.toFixed(2)}
                              </option>
                            ))}
                          </select>
                        </div>

                        <div className="sm:col-span-2">
                          <label className="block text-[11px] font-semibold mb-1">
                            Qty {sp ? `(MOQ: ${sp.minimum_order_quantity})` : ''}
                          </label>
                          <input
                            type="number"
                            min={sp ? sp.minimum_order_quantity : 1}
                            required
                            value={item.quantity_ordered}
                            onChange={(e) => {
                              const updated = [...newPOData.items];
                              updated[idx].quantity_ordered = e.target.value;
                              setNewPOData({ ...newPOData, items: updated });
                            }}
                            className="w-full px-2.5 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-semibold"
                          />
                        </div>

                        <div className="sm:col-span-2">
                          <label className="block text-[11px] font-semibold mb-1">Unit Cost ($)</label>
                          <input
                            type="number"
                            step="0.01"
                            required
                            value={item.unit_cost}
                            onChange={(e) => {
                              const updated = [...newPOData.items];
                              updated[idx].unit_cost = e.target.value;
                              setNewPOData({ ...newPOData, items: updated });
                            }}
                            className="w-full px-2.5 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-bold"
                          />
                        </div>

                        <div className="sm:col-span-2">
                          <label className="block text-[11px] font-semibold mb-1 text-slate-400">Line Total</label>
                          <div className="py-2 font-extrabold text-slate-900 dark:text-white text-xs">
                            ${lineTotal.toFixed(2)}
                          </div>
                        </div>

                        <div className="sm:col-span-1 flex justify-end">
                          {newPOData.items.length > 1 && (
                            <button
                              type="button"
                              onClick={() => handleRemoveItem(idx)}
                              className="p-2 text-slate-400 hover:text-rose-600 transition"
                              title="Remove item"
                            >
                              <Trash2 className="w-4 h-4" />
                            </button>
                          )}
                        </div>
                      </div>

                      {sp && (
                        <div className="flex items-center gap-3 text-[10px] text-slate-500 dark:text-slate-400 pt-1 border-t border-slate-100 dark:border-slate-700/60 font-mono">
                          <span>Code: {sp.supplier_product_code || sp.supplier_sku || 'N/A'}</span>
                          <span>•</span>
                          <span>Lead Time: ~{sp.lead_time_days} days</span>
                          {sp.is_preferred && (
                            <>
                              <span>•</span>
                              <span className="text-emerald-600 font-bold">⭐ PREFERRED SUPPLIER</span>
                            </>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* Delivery date & Notes */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                <div>
                  <label className="block text-xs font-semibold mb-1">Expected Delivery Date</label>
                  <input
                    type="date"
                    value={newPOData.expected_delivery_date}
                    onChange={(e) => setNewPOData({ ...newPOData, expected_delivery_date: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Order Notes / Terms</label>
                  <input
                    type="text"
                    value={newPOData.notes}
                    onChange={(e) => setNewPOData({ ...newPOData, notes: e.target.value })}
                    placeholder="Standard delivery terms, loading dock 2..."
                    className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                  />
                </div>
              </div>

              {/* Live Order Summary */}
              {newPOData.items.some((i) => i.product_id) && (
                <div className="p-3 bg-slate-100 dark:bg-slate-800/80 rounded-xl space-y-1 text-xs">
                  <div className="flex justify-between text-slate-500">
                    <span>Subtotal:</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      ${calculateSubtotal().toFixed(2)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-500">
                    <span>Estimated Tax (8%):</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      ${(calculateSubtotal() * 0.08).toFixed(2)}
                    </span>
                  </div>
                  <div className="flex justify-between text-sm font-black text-slate-900 dark:text-white pt-1 border-t border-slate-200 dark:border-slate-700">
                    <span>Total Purchase Order Amount:</span>
                    <span className="text-emerald-600 dark:text-emerald-400">
                      ${(calculateSubtotal() * 1.08).toFixed(2)}
                    </span>
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 dark:border-slate-800">
            <Button variant="outline" onClick={() => setIsCreateModalOpen(false)}>Cancel</Button>
            <Button
              type="submit"
              disabled={!newPOData.supplier_id || supplierProducts.length === 0 || submittingPO}
            >
              {submittingPO ? 'Submitting Purchase Order...' : 'Submit Purchase Order'}
            </Button>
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
              <Button type="submit" disabled={submittingReceive}>
                {submittingReceive ? 'Processing Intake...' : 'Intake Stock & Update Ledger'}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
