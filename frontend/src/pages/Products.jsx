import React, { useState, useEffect } from 'react';
import {
  Package,
  Plus,
  Search,
  Filter,
  Edit2,
  Trash2,
  AlertTriangle,
  Boxes,
  Barcode,
  Building2,
  Star,
  Clock,
  RotateCcw,
} from 'lucide-react';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';
import { useAuth } from '../context/AuthContext';
import { useDebounce } from '../hooks/useDebounce';
import { useSearchParams } from 'react-router-dom';

export const Products = () => {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const canManage = user?.role === 'manager';
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState(searchParams.get('search') || '');
  const debouncedSearch = useDebounce(search, 350);
  const [selectedCategory, setSelectedCategory] = useState('');
  const [stockFilter, setStockFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState(''); // '' (all), 'active', 'inactive'
  const [loading, setLoading] = useState(true);

  // Modals
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [currentEditProduct, setCurrentEditProduct] = useState(null);

  // Supplier Management Modal for a Product
  const [isSupplierModalOpen, setIsSupplierModalOpen] = useState(false);
  const [selectedProductForSuppliers, setSelectedProductForSuppliers] = useState(null);
  const [productSuppliers, setProductSuppliers] = useState([]);
  const [allSuppliersList, setAllSuppliersList] = useState([]);
  const [isLinkSupplierFormOpen, setIsLinkSupplierFormOpen] = useState(false);
  const [newSupplierLink, setNewSupplierLink] = useState({
    supplier_id: '',
    supplier_product_code: '',
    purchase_price: '',
    lead_time_days: 7,
    minimum_order_quantity: 1,
    is_preferred: false,
    notes: '',
  });

  // Form state
  const [formData, setFormData] = useState({
    name: '',
    category_id: '',
    sku: '',
    barcode: '',
    brand: '',
    unit: 'pcs',
    purchase_price: '',
    selling_price: '',
    tax_percentage: '8.0',
    min_stock_level: '10',
    reorder_quantity: '50',
    initial_stock: '0',
    initial_batch_number: '',
    initial_expiry_date: '',
  });

  // Fetch categories once on mount
  useEffect(() => {
    api.get('/categories')
      .then((res) => setCategories(res.data))
      .catch((err) => console.error('Failed to load categories:', err));
  }, []);

  const fetchProducts = async () => {
    setLoading(true);
    try {
      let url = `/products?`;
      if (debouncedSearch) url += `search=${encodeURIComponent(debouncedSearch)}&`;
      if (selectedCategory) url += `category_id=${selectedCategory}&`;
      if (stockFilter) url += `stock=${stockFilter}&`;
      if (statusFilter) url += `status=${statusFilter}&`;

      const pRes = await api.get(url);
      setProducts(pRes.data);
    } catch (err) {
      console.error('Failed to load products catalog:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, [debouncedSearch, selectedCategory, stockFilter, statusFilter]);

  const handleSoftDelete = async (id, name) => {
    if (!window.confirm(`Are you sure you want to deactivate and soft-delete product '${name}'?`)) return;
    try {
      await api.delete(`/products/${id}`);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to deactivate product.');
    }
  };

  const handleRestore = async (id, name) => {
    try {
      await api.put(`/products/${id}/restore`);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to reactivate product.');
    }
  };

  const handleCreateProduct = async (e) => {
    e.preventDefault();
    try {
      await api.post('/products', {
        ...formData,
        category_id: parseInt(formData.category_id),
        purchase_price: parseFloat(formData.purchase_price) || 0,
        selling_price: parseFloat(formData.selling_price) || 0,
        tax_percentage: parseFloat(formData.tax_percentage) || 0,
        min_stock_level: parseInt(formData.min_stock_level) || 10,
        reorder_quantity: parseInt(formData.reorder_quantity) || 50,
        initial_stock: parseInt(formData.initial_stock) || 0,
      });
      setIsAddModalOpen(false);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to create product.');
    }
  };

  const handleUpdateProduct = async (e) => {
    e.preventDefault();
    try {
      await api.put(`/products/${currentEditProduct.id}`, {
        name: currentEditProduct.name,
        category_id: parseInt(currentEditProduct.category_id),
        barcode: currentEditProduct.barcode,
        brand: currentEditProduct.brand,
        unit: currentEditProduct.unit,
        purchase_price: parseFloat(currentEditProduct.purchase_price),
        selling_price: parseFloat(currentEditProduct.selling_price),
        min_stock_level: parseInt(currentEditProduct.min_stock_level),
        reorder_quantity: parseInt(currentEditProduct.reorder_quantity),
      });
      setIsEditModalOpen(false);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update product.');
    }
  };

  const openProductSuppliers = async (product) => {
    setSelectedProductForSuppliers(product);
    setIsLinkSupplierFormOpen(false);
    setNewSupplierLink({
      supplier_id: '',
      supplier_product_code: `SUP-${product.sku}`,
      purchase_price: product.purchase_price || 0.0,
      lead_time_days: 7,
      minimum_order_quantity: product.reorder_quantity || 1,
      is_preferred: false,
      notes: '',
    });
    try {
      const [spRes, supRes] = await Promise.all([
        api.get(`/products/${product.id}/suppliers`),
        api.get('/suppliers'),
      ]);
      setProductSuppliers(spRes.data);
      setAllSuppliersList(supRes.data);
      setIsSupplierModalOpen(true);
    } catch (err) {
      console.error('Failed to load product suppliers:', err);
    }
  };

  const handleLinkSupplierToProduct = async (e) => {
    e.preventDefault();
    if (!selectedProductForSuppliers || !newSupplierLink.supplier_id) return;
    try {
      await api.post(`/products/${selectedProductForSuppliers.id}/suppliers`, {
        supplier_id: parseInt(newSupplierLink.supplier_id),
        supplier_product_code: newSupplierLink.supplier_product_code || null,
        purchase_price: parseFloat(newSupplierLink.purchase_price) || 0.0,
        lead_time_days: parseInt(newSupplierLink.lead_time_days) || 7,
        minimum_order_quantity: parseInt(newSupplierLink.minimum_order_quantity) || 1,
        is_preferred: Boolean(newSupplierLink.is_preferred),
        notes: newSupplierLink.notes || null,
      });
      setIsLinkSupplierFormOpen(false);
      const res = await api.get(`/products/${selectedProductForSuppliers.id}/suppliers`);
      setProductSuppliers(res.data);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to link supplier.');
    }
  };

  const handleSetPreferredSupplierForProduct = async (supplierId) => {
    if (!selectedProductForSuppliers) return;
    try {
      await api.put(`/products/${selectedProductForSuppliers.id}/suppliers/${supplierId}`, {
        is_preferred: true,
      });
      const res = await api.get(`/products/${selectedProductForSuppliers.id}/suppliers`);
      setProductSuppliers(res.data);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to set preferred supplier.');
    }
  };

  const handleUnlinkSupplierFromProduct = async (supplierId) => {
    if (!confirm('Remove this supplier from this product?')) return;
    try {
      await api.delete(`/products/${selectedProductForSuppliers.id}/suppliers/${supplierId}`);
      const res = await api.get(`/products/${selectedProductForSuppliers.id}/suppliers`);
      setProductSuppliers(res.data);
      fetchProducts();
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to remove supplier.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Top action header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Products & Catalog Management
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Maintain retail SKUs, barcodes, pricing, stock thresholds and category mappings.
          </p>
        </div>
        {canManage && (
          <Button onClick={() => setIsAddModalOpen(true)} icon={Plus}>
            Add Product
          </Button>
        )}
      </div>

      {/* Filter and Search Bar */}
      <div className="p-3 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl flex flex-wrap items-center gap-3 shadow-subtle">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by product name, SKU, or barcode..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] focus:border-slate-400 dark:focus:border-white/[0.2] focus:bg-white dark:focus:bg-obsidian-900 focus:outline-none transition text-slate-900 dark:text-white"
          />
        </div>

        {/* Category dropdown */}
        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="px-3 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-700 dark:text-slate-300 focus:outline-none"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>{c.name}</option>
          ))}
        </select>

        {/* Stock availability filter */}
        <select
          value={stockFilter}
          onChange={(e) => setStockFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-700 dark:text-slate-300 focus:outline-none"
        >
          <option value="">All Stock Levels</option>
          <option value="in_stock">In Stock (Healthy)</option>
          <option value="low_stock">Low Stock Alert</option>
          <option value="out_of_stock">Out of Stock</option>
        </select>

        {/* Status filter (Active vs Soft-Deleted) */}
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-700 dark:text-slate-300 focus:outline-none font-medium"
        >
          <option value="">All Record Statuses</option>
          <option value="active">Active Only</option>
          <option value="inactive">Soft-Deleted / Inactive</option>
        </select>
      </div>

      {/* Products Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Product &amp; SKU</th>
                <th className="px-5 py-3">Category</th>
                {canManage && <th className="px-5 py-3">Supplier</th>}
                <th className="px-5 py-3">{canManage ? 'Cost / Price' : 'Retail Price'}</th>
                <th className="px-5 py-3">Available Stock</th>
                <th className="px-5 py-3">Thresholds</th>
                <th className="px-5 py-3">Status</th>
                {canManage && <th className="px-5 py-3 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {products.length === 0 ? (
                <tr>
                  <td colSpan={canManage ? "8" : "6"} className="px-5 py-12 text-center text-slate-400 font-mono">
                    No products matched your search filter.
                  </td>
                </tr>
              ) : (
                products.map((p) => (
                  <tr
                    key={p.id}
                    className={`hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition ${
                      p.status === 'inactive' ? 'opacity-65 bg-slate-50/40 dark:bg-obsidian-950/40' : ''
                    }`}
                  >
                    <td className="px-5 py-3.5">
                      <div className="font-semibold text-slate-900 dark:text-white">{p.name}</div>
                      <div className="flex items-center gap-2 mt-0.5 text-slate-400">
                        <span className="font-mono text-[10px]">{p.sku}</span>
                        {p.barcode && <span className="text-[10px] text-slate-500 font-mono">[{p.barcode}]</span>}
                      </div>
                    </td>
                    <td className="px-5 py-3.5 text-slate-600 dark:text-slate-400">{p.category_name}</td>
                    {canManage && (
                      <td className="px-5 py-3.5">
                        {p.preferred_supplier_name ? (
                          <div>
                            <div className="flex items-center gap-1.5 font-medium text-slate-800 dark:text-slate-200">
                              <span className="truncate max-w-[140px]" title={p.preferred_supplier_name}>
                                {p.preferred_supplier_name}
                              </span>
                              {p.additional_suppliers_count > 0 && (
                                <span className="text-[10px] bg-slate-100 dark:bg-obsidian-800 text-slate-600 dark:text-slate-400 px-1.5 py-0.5 rounded font-mono">
                                  +{p.additional_suppliers_count}
                                </span>
                              )}
                            </div>
                            <button
                              onClick={() => openProductSuppliers(p)}
                              className="text-[10px] text-emerald-600 dark:text-emerald-400 hover:underline block mt-0.5 font-mono"
                            >
                              Manage suppliers
                            </button>
                          </div>
                        ) : (
                          <div>
                            <span className="text-slate-400 italic text-[11px] block">Unassigned</span>
                            <button
                              onClick={() => openProductSuppliers(p)}
                              className="text-[10px] text-emerald-600 dark:text-emerald-400 hover:underline block mt-0.5 font-mono"
                            >
                              + Link Supplier
                            </button>
                          </div>
                        )}
                      </td>
                    )}
                    <td className="px-5 py-3.5 font-mono">
                      <span className="font-semibold text-slate-900 dark:text-white">${p.selling_price.toFixed(2)}</span>
                      {canManage && (
                        <span className="text-slate-400 text-[10px] block">Cost: ${p.purchase_price.toFixed(2)}</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 font-mono">
                      <span className="font-bold text-sm text-slate-900 dark:text-white tabular-nums">
                        {p.quantity_available} <span className="text-xs font-normal text-slate-400 font-sans">{p.unit}</span>
                      </span>
                      <span className="block text-[10px] text-slate-400">On hand: {p.quantity_on_hand}</span>
                    </td>
                    <td className="px-5 py-3.5 text-slate-500 font-mono text-[11px]">
                      <div>Min: {p.min_stock_level}</div>
                      <div className="text-[10px] text-slate-400">Reorder: {p.reorder_quantity}</div>
                    </td>
                    <td className="px-5 py-3.5">
                      {p.status === 'inactive' ? (
                        <Badge variant="danger" size="sm">Soft-Deleted</Badge>
                      ) : p.quantity_available <= 0 ? (
                        <Badge variant="danger" size="sm">Out of Stock</Badge>
                      ) : p.quantity_available <= p.min_stock_level ? (
                        <Badge variant="warning" size="sm">Low Stock</Badge>
                      ) : (
                        <Badge variant="success" size="sm">In Stock</Badge>
                      )}
                    </td>
                    {canManage && (
                      <td className="px-5 py-3.5 text-right">
                        <div className="flex items-center justify-end gap-1">
                          {p.status !== 'inactive' ? (
                            <>
                              <Button
                                variant="ghost"
                                size="sm"
                                title="Edit Product"
                                onClick={() => {
                                  setCurrentEditProduct(p);
                                  setIsEditModalOpen(true);
                                }}
                              >
                                <Edit2 className="w-3.5 h-3.5" />
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                title="Soft Delete Product"
                                onClick={() => handleSoftDelete(p.id, p.name)}
                                className="text-slate-400 hover:text-rose-600"
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                              </Button>
                            </>
                          ) : (
                            <Button
                              variant="outline"
                              size="sm"
                              title="Reactivate Product"
                              onClick={() => handleRestore(p.id, p.name)}
                              icon={RotateCcw}
                            >
                              Restore
                            </Button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Product Modal */}
      <Modal isOpen={isAddModalOpen} onClose={() => setIsAddModalOpen(false)} title="Register New Product" maxWidth="max-w-2xl">
        <form onSubmit={handleCreateProduct} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Product Name *</label>
              <input
                type="text"
                required
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="Whole Grain Bread 500g"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Category *</label>
              <select
                required
                value={formData.category_id}
                onChange={(e) => setFormData({ ...formData, category_id: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              >
                <option value="">Select Category</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">SKU Code *</label>
              <input
                type="text"
                required
                value={formData.sku}
                onChange={(e) => setFormData({ ...formData, sku: e.target.value.toUpperCase() })}
                placeholder="BREAD-WHL-500G"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Barcode</label>
              <input
                type="text"
                value={formData.barcode}
                onChange={(e) => setFormData({ ...formData, barcode: e.target.value })}
                placeholder="0123456789"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Unit of Measure</label>
              <input
                type="text"
                value={formData.unit}
                onChange={(e) => setFormData({ ...formData, unit: e.target.value })}
                placeholder="pcs, kg, box"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Purchase Cost ($)</label>
              <input
                type="number"
                step="0.01"
                required
                value={formData.purchase_price}
                onChange={(e) => setFormData({ ...formData, purchase_price: e.target.value })}
                placeholder="2.50"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Selling Price ($)</label>
              <input
                type="number"
                step="0.01"
                required
                value={formData.selling_price}
                onChange={(e) => setFormData({ ...formData, selling_price: e.target.value })}
                placeholder="4.99"
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Min Stock Threshold</label>
              <input
                type="number"
                required
                value={formData.min_stock_level}
                onChange={(e) => setFormData({ ...formData, min_stock_level: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Reorder Quantity</label>
              <input
                type="number"
                required
                value={formData.reorder_quantity}
                onChange={(e) => setFormData({ ...formData, reorder_quantity: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
          </div>

          <div className="p-4 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-200 dark:border-slate-800">
            <h4 className="text-xs font-bold text-slate-700 dark:text-slate-300 mb-2">Initial Opening Batch (Optional)</h4>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="text-[10px] text-slate-400 block mb-1">Opening Stock</label>
                <input
                  type="number"
                  value={formData.initial_stock}
                  onChange={(e) => setFormData({ ...formData, initial_stock: e.target.value })}
                  className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="text-[10px] text-slate-400 block mb-1">Batch Number</label>
                <input
                  type="text"
                  value={formData.initial_batch_number}
                  onChange={(e) => setFormData({ ...formData, initial_batch_number: e.target.value })}
                  placeholder="BATCH-001"
                  className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="text-[10px] text-slate-400 block mb-1">Expiry Date</label>
                <input
                  type="date"
                  value={formData.initial_expiry_date}
                  onChange={(e) => setFormData({ ...formData, initial_expiry_date: e.target.value })}
                  className="w-full px-2.5 py-1.5 rounded-lg text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setIsAddModalOpen(false)}>Cancel</Button>
            <Button type="submit">Save Product</Button>
          </div>
        </form>
      </Modal>

      {/* Edit Product Modal */}
      {currentEditProduct && (
        <Modal isOpen={isEditModalOpen} onClose={() => setIsEditModalOpen(false)} title={`Edit Product: ${currentEditProduct.name}`}>
          <form onSubmit={handleUpdateProduct} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Product Name</label>
              <input
                type="text"
                required
                value={currentEditProduct.name}
                onChange={(e) => setCurrentEditProduct({ ...currentEditProduct, name: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Purchase Price ($)</label>
                <input
                  type="number"
                  step="0.01"
                  value={currentEditProduct.purchase_price}
                  onChange={(e) => setCurrentEditProduct({ ...currentEditProduct, purchase_price: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Selling Price ($)</label>
                <input
                  type="number"
                  step="0.01"
                  value={currentEditProduct.selling_price}
                  onChange={(e) => setCurrentEditProduct({ ...currentEditProduct, selling_price: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold mb-1">Min Stock Level</label>
                <input
                  type="number"
                  value={currentEditProduct.min_stock_level}
                  onChange={(e) => setCurrentEditProduct({ ...currentEditProduct, min_stock_level: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Reorder Quantity</label>
                <input
                  type="number"
                  value={currentEditProduct.reorder_quantity}
                  onChange={(e) => setCurrentEditProduct({ ...currentEditProduct, reorder_quantity: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setIsEditModalOpen(false)}>Cancel</Button>
              <Button type="submit">Update Details</Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Product Suppliers Management Modal */}
      {selectedProductForSuppliers && (
        <Modal
          isOpen={isSupplierModalOpen}
          onClose={() => setIsSupplierModalOpen(false)}
          title={`Associated Suppliers: ${selectedProductForSuppliers.name}`}
          maxWidth="max-w-3xl"
        >
          <div className="space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl text-xs">
              <div>
                <span className="font-bold text-slate-800 dark:text-slate-200">
                  {selectedProductForSuppliers.name}
                </span>
                <span className="text-slate-400 font-mono ml-2">({selectedProductForSuppliers.sku})</span>
                <p className="text-[11px] text-slate-400 mt-0.5">
                  Standard catalogue price: ${selectedProductForSuppliers.purchase_price.toFixed(2)} • Reorder Qty: {selectedProductForSuppliers.reorder_quantity} {selectedProductForSuppliers.unit}
                </p>
              </div>
              {canManage && (
                <Button
                  size="sm"
                  onClick={() => setIsLinkSupplierFormOpen(!isLinkSupplierFormOpen)}
                  icon={Plus}
                >
                  {isLinkSupplierFormOpen ? 'Close Form' : 'Link Another Supplier'}
                </Button>
              )}
            </div>

            {/* Inline Link Supplier Form */}
            {isLinkSupplierFormOpen && (
              <form onSubmit={handleLinkSupplierToProduct} className="p-4 bg-brand-50/50 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-900 rounded-xl space-y-3 text-xs">
                <span className="font-bold text-brand-900 dark:text-brand-300 block">
                  Associate a Wholesale Supplier
                </span>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold mb-1">Select Supplier *</label>
                    <select
                      required
                      value={newSupplierLink.supplier_id}
                      onChange={(e) => setNewSupplierLink({ ...newSupplierLink, supplier_id: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                    >
                      <option value="">Select wholesale vendor...</option>
                      {allSuppliersList.map((s) => (
                        <option key={s.id} value={s.id}>{s.name} ({s.contact_person || 'Vendor'})</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold mb-1">Supplier Product Code</label>
                    <input
                      type="text"
                      value={newSupplierLink.supplier_product_code}
                      onChange={(e) => setNewSupplierLink({ ...newSupplierLink, supplier_product_code: e.target.value })}
                      placeholder="e.g. SUP-SKU-99"
                      className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-mono"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold mb-1">Purchase Price ($) *</label>
                    <input
                      type="number"
                      step="0.01"
                      required
                      value={newSupplierLink.purchase_price}
                      onChange={(e) => setNewSupplierLink({ ...newSupplierLink, purchase_price: e.target.value })}
                      placeholder="12.00"
                      className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-bold"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold mb-1">Lead Time (Days)</label>
                    <input
                      type="number"
                      min="1"
                      required
                      value={newSupplierLink.lead_time_days}
                      onChange={(e) => setNewSupplierLink({ ...newSupplierLink, lead_time_days: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold mb-1">Min Order Qty (MOQ)</label>
                    <input
                      type="number"
                      min="1"
                      required
                      value={newSupplierLink.minimum_order_quantity}
                      onChange={(e) => setNewSupplierLink({ ...newSupplierLink, minimum_order_quantity: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                    />
                  </div>
                </div>
                <div className="flex items-center justify-between pt-1">
                  <div className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      id="link_pref_check"
                      checked={newSupplierLink.is_preferred}
                      onChange={(e) => setNewSupplierLink({ ...newSupplierLink, is_preferred: e.target.checked })}
                      className="w-4 h-4 rounded text-brand-600 focus:ring-brand-500"
                    />
                    <label htmlFor="link_pref_check" className="font-semibold text-slate-700 dark:text-slate-300 cursor-pointer">
                      Set as Preferred Supplier
                    </label>
                  </div>
                  <Button type="submit" size="sm">Save Association</Button>
                </div>
              </form>
            )}

            {/* List of associated suppliers */}
            {productSuppliers.length === 0 ? (
              <div className="py-8 text-center text-slate-400 text-xs">
                <Building2 className="w-8 h-8 mx-auto text-slate-300 dark:text-slate-600 mb-1" />
                No suppliers linked to this product yet.
              </div>
            ) : (
              <div className="overflow-x-auto border border-slate-200 dark:border-slate-800 rounded-xl overflow-hidden">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
                    <tr>
                      <th className="px-4 py-2.5">Supplier Name</th>
                      <th className="px-4 py-2.5">Supplier Code</th>
                      <th className="px-4 py-2.5">Purchase Price</th>
                      <th className="px-4 py-2.5">Lead Time</th>
                      <th className="px-4 py-2.5">MOQ</th>
                      <th className="px-4 py-2.5">Status</th>
                      {canManage && <th className="px-4 py-2.5 text-right">Actions</th>}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {productSuppliers.map((sp) => (
                      <tr key={sp.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30">
                        <td className="px-4 py-3 font-bold text-slate-900 dark:text-white">
                          {sp.supplier_name}
                        </td>
                        <td className="px-4 py-3 font-mono text-slate-500">
                          {sp.supplier_product_code || '—'}
                        </td>
                        <td className="px-4 py-3 font-extrabold text-slate-900 dark:text-white">
                          ${sp.purchase_price.toFixed(2)}
                        </td>
                        <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                          {sp.lead_time_days} days
                        </td>
                        <td className="px-4 py-3 font-semibold text-slate-700 dark:text-slate-300">
                          {sp.minimum_order_quantity}
                        </td>
                        <td className="px-4 py-3">
                          {sp.is_preferred ? (
                            <Badge variant="success" size="sm">
                              ⭐ PREFERRED
                            </Badge>
                          ) : (
                            <button
                              disabled={!canManage}
                              onClick={() => handleSetPreferredSupplierForProduct(sp.supplier_id)}
                              className="text-[10px] text-slate-400 hover:text-brand-600 font-semibold"
                              title="Set as preferred supplier"
                            >
                              Set Preferred
                            </button>
                          )}
                        </td>
                        {canManage && (
                          <td className="px-4 py-3 text-right">
                            <button
                              onClick={() => handleUnlinkSupplierFromProduct(sp.supplier_id)}
                              title="Remove relationship"
                              className="p-1 text-slate-400 hover:text-rose-600"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </Modal>
      )}
    </div>
  );
};
