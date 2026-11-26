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
} from 'lucide-react';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';

export const Products = () => {
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [stockFilter, setStockFilter] = useState('');
  const [loading, setLoading] = useState(true);

  // Modals
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [currentEditProduct, setCurrentEditProduct] = useState(null);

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

  const fetchProducts = async () => {
    setLoading(true);
    try {
      let url = `/products?`;
      if (search) url += `search=${encodeURIComponent(search)}&`;
      if (selectedCategory) url += `category_id=${selectedCategory}&`;
      if (stockFilter) url += `stock=${stockFilter}&`;

      const [pRes, cRes] = await Promise.all([
        api.get(url),
        api.get('/categories'),
      ]);
      setProducts(pRes.data);
      setCategories(cRes.data);
    } catch (err) {
      console.error('Failed to load products catalog:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProducts();
  }, [search, selectedCategory, stockFilter]);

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

  return (
    <div className="space-y-6">
      {/* Top action header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            Products & Catalog Management
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Maintain retail SKUs, barcodes, pricing, stock thresholds and category mappings.
          </p>
        </div>
        <Button onClick={() => setIsAddModalOpen(true)} icon={Plus}>
          Add Product
        </Button>
      </div>

      {/* Filter and Search Bar */}
      <div className="p-4 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl flex flex-wrap items-center gap-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by product name, SKU, or barcode..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 focus:outline-none focus:border-brand-500"
          />
        </div>

        {/* Category dropdown */}
        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 focus:outline-none"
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
          className="px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800/80 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 focus:outline-none"
        >
          <option value="">All Stock Levels</option>
          <option value="in_stock">In Stock (Healthy)</option>
          <option value="low_stock">Low Stock Alert</option>
          <option value="out_of_stock">Out of Stock</option>
        </select>
      </div>

      {/* Products Table */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 dark:text-slate-400 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
              <tr>
                <th className="px-6 py-3.5">Product & SKU</th>
                <th className="px-6 py-3.5">Category</th>
                <th className="px-6 py-3.5">Cost / Price</th>
                <th className="px-6 py-3.5">Available Stock</th>
                <th className="px-6 py-3.5">Thresholds</th>
                <th className="px-6 py-3.5">Status</th>
                <th className="px-6 py-3.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {products.length === 0 ? (
                <tr>
                  <td colSpan="7" className="px-6 py-12 text-center text-slate-400">
                    No products matched your search filter.
                  </td>
                </tr>
              ) : (
                products.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/30 transition">
                    <td className="px-6 py-4">
                      <div className="font-bold text-slate-900 dark:text-white">{p.name}</div>
                      <div className="flex items-center gap-2 mt-0.5 text-slate-400">
                        <span className="font-mono">{p.sku}</span>
                        {p.barcode && <span className="text-[10px] text-slate-500 font-mono">[{p.barcode}]</span>}
                      </div>
                    </td>
                    <td className="px-6 py-4 text-slate-600 dark:text-slate-400">{p.category_name}</td>
                    <td className="px-6 py-4">
                      <span className="font-bold text-slate-900 dark:text-white">${p.selling_price.toFixed(2)}</span>
                      <span className="text-slate-400 text-[10px] block">Cost: ${p.purchase_price.toFixed(2)}</span>
                    </td>
                    <td className="px-6 py-4">
                      <span className="font-extrabold text-sm text-slate-900 dark:text-white">
                        {p.quantity_available} <span className="text-xs font-normal text-slate-400">{p.unit}</span>
                      </span>
                      <span className="block text-[10px] text-slate-400">On hand: {p.quantity_on_hand}</span>
                    </td>
                    <td className="px-6 py-4 text-slate-500">
                      <div>Min: {p.min_stock_level}</div>
                      <div className="text-[10px]">Reorder Qty: {p.reorder_quantity}</div>
                    </td>
                    <td className="px-6 py-4">
                      {p.quantity_available <= 0 ? (
                        <Badge variant="danger" size="sm">Out of Stock</Badge>
                      ) : p.quantity_available <= p.min_stock_level ? (
                        <Badge variant="warning" size="sm">Low Stock</Badge>
                      ) : (
                        <Badge variant="success" size="sm">In Stock</Badge>
                      )}
                    </td>
                    <td className="px-6 py-4 text-right">
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setCurrentEditProduct(p);
                          setIsEditModalOpen(true);
                        }}
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </Button>
                    </td>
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
    </div>
  );
};
