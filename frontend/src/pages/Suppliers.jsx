import React, { useState, useEffect } from 'react';
import {
  Users,
  Plus,
  Phone,
  Mail,
  MapPin,
  Building2,
  Globe,
  FileText,
  CheckCircle2,
  AlertCircle,
  Edit2,
  Trash2,
  Star,
  Clock,
  DollarSign,
  PackageCheck,
  Search,
  SlidersHorizontal,
  ExternalLink,
  Package,
  Layers,
  ArrowRight,
  TrendingUp,
  Receipt,
  X,
} from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';
import { useAuth } from '../context/AuthContext';
import { Link } from 'react-router-dom';
import { useDebounce } from '../hooks/useDebounce';

export const Suppliers = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'manager';

  const [suppliers, setSuppliers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const debouncedSearch = useDebounce(search, 350);
  const [statusFilter, setStatusFilter] = useState('');

  // Modals
  const [isFormModalOpen, setIsFormModalOpen] = useState(false);
  const [isEditing, setIsEditing] = useState(false);
  const [editingSupplierId, setEditingSupplierId] = useState(null);
  const [isSavingSupplier, setIsSavingSupplier] = useState(false);
  const [isSavingLink, setIsSavingLink] = useState(false);
  const [isSavingEditLink, setIsSavingEditLink] = useState(false);

  // Profile Drawer / View
  const [selectedSupplier, setSelectedSupplier] = useState(null);
  const [supplierDetail, setSupplierDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  // Link Product Modal
  const [isLinkModalOpen, setIsLinkModalOpen] = useState(false);
  const [allProducts, setAllProducts] = useState([]);
  const [allCategories, setAllCategories] = useState([]);
  const [linkMode, setLinkMode] = useState('existing'); // 'existing' | 'new'

  // Edit Link Modal
  const [isEditLinkModalOpen, setIsEditLinkModalOpen] = useState(false);
  const [editingLink, setEditingLink] = useState(null);

  // Supplier Form State (4 organized sections)
  const [formData, setFormData] = useState({
    name: '',
    contact_person: '',
    phone: '',
    email: '',
    alternate_phone: '',
    address: '',
    city: '',
    state: '',
    postal_code: '',
    tax_id: '',
    website: '',
    notes: '',
    status: 'active',
  });

  // Link Product Form State
  const [linkData, setLinkData] = useState({
    product_id: '',
    new_product_name: '',
    new_product_category_id: '',
    new_product_sku: '',
    new_product_selling_price: '',
    supplier_product_code: '',
    purchase_price: '',
    lead_time_days: 7,
    minimum_order_quantity: 1,
    is_preferred: false,
    notes: '',
  });

  const fetchSuppliers = async () => {
    setLoading(true);
    try {
      let url = '/suppliers?';
      if (debouncedSearch) url += `search=${encodeURIComponent(debouncedSearch)}&`;
      if (statusFilter) url += `status=${encodeURIComponent(statusFilter)}&`;
      const res = await api.get(url);
      setSuppliers(res.data);
    } catch (err) {
      console.error('Failed to load suppliers:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSuppliers();
  }, [debouncedSearch, statusFilter]);

  const loadSupplierDetail = async (supplierId) => {
    setLoadingDetail(true);
    try {
      const res = await api.get(`/suppliers/${supplierId}`);
      setSupplierDetail(res.data);
    } catch (err) {
      console.error('Failed to load supplier detail:', err);
    } finally {
      setLoadingDetail(false);
    }
  };

  const handleOpenProfile = (supplier) => {
    setSelectedSupplier(supplier);
    loadSupplierDetail(supplier.id);
  };

  const handleOpenAddSupplier = () => {
    setIsEditing(false);
    setEditingSupplierId(null);
    setFormData({
      name: '',
      contact_person: '',
      phone: '',
      email: '',
      alternate_phone: '',
      address: '',
      city: '',
      state: '',
      postal_code: '',
      tax_id: '',
      website: '',
      notes: '',
      status: 'active',
    });
    setIsFormModalOpen(true);
  };

  const handleOpenEditSupplier = (s) => {
    setIsEditing(true);
    setEditingSupplierId(s.id);
    setFormData({
      name: s.name || '',
      contact_person: s.contact_person || '',
      phone: s.phone || '',
      email: s.email || '',
      alternate_phone: s.alternate_phone || '',
      address: s.address || '',
      city: s.city || '',
      state: s.state || '',
      postal_code: s.postal_code || '',
      tax_id: s.tax_id || '',
      website: s.website || '',
      notes: s.notes || '',
      status: s.status || 'active',
    });
    setIsFormModalOpen(true);
  };

  const handleSaveSupplier = async (e) => {
    e.preventDefault();
    setIsSavingSupplier(true);
    try {
      if (isEditing) {
        await api.put(`/suppliers/${editingSupplierId}`, formData);
      } else {
        await api.post('/suppliers', formData);
      }
      setIsFormModalOpen(false);
      fetchSuppliers();
      if (selectedSupplier && selectedSupplier.id === editingSupplierId) {
        loadSupplierDetail(editingSupplierId);
      }
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to save supplier.');
    } finally {
      setIsSavingSupplier(false);
    }
  };

  const handleDeleteSupplier = async (s) => {
    if (!confirm(`Are you sure you want to deactivate and soft-delete supplier '${s.name}'?`)) {
      return;
    }
    try {
      const res = await api.delete(`/suppliers/${s.id}`);
      alert(res.data.message || 'Supplier deactivated.');
      fetchSuppliers();
      if (selectedSupplier && selectedSupplier.id === s.id) {
        setSelectedSupplier(null);
      }
      setIsFormModalOpen(false);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to deactivate supplier.');
    }
  };

  const handleRestoreSupplier = async (s) => {
    try {
      const res = await api.put(`/suppliers/${s.id}/restore`);
      alert(res.data.message || 'Supplier reactivated.');
      fetchSuppliers();
      if (selectedSupplier && selectedSupplier.id === s.id) {
        loadSupplierDetail(s.id);
      }
      setIsFormModalOpen(false);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to reactivate supplier.');
    }
  };

  const handleOpenLinkProduct = async () => {
    setLinkMode('existing');
    setLinkData({
      product_id: '',
      new_product_name: '',
      new_product_category_id: '',
      new_product_sku: '',
      new_product_selling_price: '',
      supplier_product_code: '',
      purchase_price: '',
      lead_time_days: 7,
      minimum_order_quantity: 1,
      is_preferred: false,
      notes: '',
    });
    try {
      const [pRes, cRes] = await Promise.all([
        api.get('/products?limit=100'),
        api.get('/categories'),
      ]);
      setAllProducts(pRes.data);
      setAllCategories(cRes.data);
      setIsLinkModalOpen(true);
    } catch (err) {
      console.error('Failed to load catalogue products:', err);
    }
  };

  const handleSaveProductLink = async (e) => {
    e.preventDefault();
    if (!selectedSupplier) return;
    setIsSavingLink(true);
    try {
      const payload = {
        supplier_product_code: linkData.supplier_product_code || null,
        purchase_price: parseFloat(linkData.purchase_price) || 0.0,
        lead_time_days: parseInt(linkData.lead_time_days) || 7,
        minimum_order_quantity: parseInt(linkData.minimum_order_quantity) || 1,
        is_preferred: Boolean(linkData.is_preferred),
        notes: linkData.notes || null,
      };

      if (linkMode === 'existing') {
        if (!linkData.product_id) {
          alert('Please select an existing product from the catalogue.');
          setIsSavingLink(false);
          return;
        }
        payload.product_id = parseInt(linkData.product_id);
      } else {
        if (!linkData.new_product_name) {
          alert('Please enter a name for the new product.');
          setIsSavingLink(false);
          return;
        }
        payload.new_product_name = linkData.new_product_name;
        payload.new_product_category_id = linkData.new_product_category_id ? parseInt(linkData.new_product_category_id) : null;
        payload.new_product_sku = linkData.new_product_sku || null;
        payload.new_product_selling_price = linkData.new_product_selling_price ? parseFloat(linkData.new_product_selling_price) : null;
      }

      await api.post(`/suppliers/${selectedSupplier.id}/products`, payload);
      setIsLinkModalOpen(false);
      await Promise.all([
        loadSupplierDetail(selectedSupplier.id),
        fetchSuppliers(),
      ]);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to link product to supplier.');
    } finally {
      setIsSavingLink(false);
    }
  };

  const handleOpenEditLink = (sp) => {
    setEditingLink(sp);
    setLinkData({
      supplier_product_code: sp.supplier_product_code || '',
      purchase_price: sp.purchase_price || 0.0,
      lead_time_days: sp.lead_time_days || 7,
      minimum_order_quantity: sp.minimum_order_quantity || 1,
      is_preferred: sp.is_preferred || false,
      notes: sp.notes || '',
    });
    setIsEditLinkModalOpen(true);
  };

  const handleUpdateProductLink = async (e) => {
    e.preventDefault();
    if (!selectedSupplier || !editingLink) return;
    setIsSavingEditLink(true);
    try {
      await api.put(`/suppliers/${selectedSupplier.id}/products/${editingLink.product_id}`, {
        supplier_product_code: linkData.supplier_product_code,
        purchase_price: parseFloat(linkData.purchase_price),
        lead_time_days: parseInt(linkData.lead_time_days),
        minimum_order_quantity: parseInt(linkData.minimum_order_quantity),
        is_preferred: Boolean(linkData.is_preferred),
        notes: linkData.notes,
      });
      setIsEditLinkModalOpen(false);
      await Promise.all([
        loadSupplierDetail(selectedSupplier.id),
        fetchSuppliers(),
      ]);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to update purchasing details.');
    } finally {
      setIsSavingEditLink(false);
    }
  };

  const handleSetPreferredSupplier = async (sp) => {
    if (!selectedSupplier) return;
    try {
      await api.put(`/suppliers/${selectedSupplier.id}/products/${sp.product_id}`, {
        is_preferred: true,
      });
      await Promise.all([
        loadSupplierDetail(selectedSupplier.id),
        fetchSuppliers(),
      ]);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to set preferred supplier.');
    }
  };

  const handleUnlinkProduct = async (sp) => {
    if (!confirm(`Remove product '${sp.product_name}' from supplier '${selectedSupplier.name}'?`)) {
      return;
    }
    try {
      await api.delete(`/suppliers/${selectedSupplier.id}/products/${sp.product_id}`);
      await Promise.all([
        loadSupplierDetail(selectedSupplier.id),
        fetchSuppliers(),
      ]);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to remove product from supplier.');
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Supplier & Vendor Directory
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Manage wholesale supplier accounts, product catalogues, lead times, and preferred vendor rules.
          </p>
        </div>
        {canManage && (
          <Button onClick={handleOpenAddSupplier} icon={Plus}>
            Add Supplier
          </Button>
        )}
      </div>

      {/* Filter and Search Bar */}
      <div className="p-3 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl flex flex-wrap items-center gap-3 shadow-subtle">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search by company, contact person, phone, email or GST..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-4 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-800 dark:text-slate-100 placeholder:text-slate-400 focus:outline-none focus:border-slate-400 dark:focus:border-white/[0.2] transition"
          />
        </div>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-700 dark:text-slate-300 focus:outline-none"
        >
          <option value="">All Statuses</option>
          <option value="active">Active Vendors</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      {/* Supplier Cards Grid */}
      {loading ? (
        <div className="py-12 flex justify-center">
          <div className="w-6 h-6 border-2 border-slate-400 border-t-transparent rounded-full animate-spin" />
        </div>
      ) : suppliers.length === 0 ? (
        <div className="p-12 text-center bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl text-slate-400 font-mono text-xs">
          <Users className="w-8 h-8 mx-auto text-slate-400 mb-2 opacity-50" />
          <p className="font-semibold text-slate-700 dark:text-slate-300">No suppliers found</p>
          <p className="text-[11px] mt-1 text-slate-400">Register wholesale vendors to link products and manage purchase orders.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {suppliers.map((s) => (
            <div
              key={s.id}
              className="p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition flex flex-col justify-between group"
            >
              <div>
                <div className="flex items-center justify-between mb-3">
                  <div className="w-9 h-9 rounded-lg bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20 flex items-center justify-center font-bold">
                    <Building2 className="w-4 h-4" />
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={s.status === 'active' ? 'success' : 'neutral'} size="sm">
                      {s.status.toUpperCase()}
                    </Badge>
                    {canManage && (
                      <button
                        onClick={() => handleOpenEditSupplier(s)}
                        title="Edit Supplier"
                        className="p-1 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 transition"
                      >
                        <Edit2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>

                <h3 className="font-semibold text-sm text-slate-900 dark:text-white leading-tight">
                  {s.name}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 font-normal">
                  Contact: <span className="font-medium text-slate-700 dark:text-slate-300">{s.contact_person || 'N/A'}</span>
                </p>

                <div className="mt-4 space-y-1.5 text-xs text-slate-500 dark:text-slate-400 font-mono">
                  <p className="flex items-center gap-2">
                    <Phone className="w-3.5 h-3.5 text-blue-500/70 shrink-0" />
                    <span>{s.phone}</span>
                    {s.alternate_phone && (
                      <span className="text-[10px] text-slate-400 font-mono">({s.alternate_phone})</span>
                    )}
                  </p>
                  {s.email && (
                    <p className="flex items-center gap-2 truncate">
                      <Mail className="w-3.5 h-3.5 text-emerald-500/70 shrink-0" />
                      <span className="truncate">{s.email}</span>
                    </p>
                  )}
                  {s.address && (
                    <p className="flex items-center gap-2 truncate font-sans text-xs">
                      <MapPin className="w-3.5 h-3.5 text-amber-500/70 shrink-0" />
                      <span className="truncate">
                        {s.address}{s.city ? `, ${s.city}` : ''}
                      </span>
                    </p>
                  )}
                  {s.tax_id && (
                    <p className="text-[11px] font-mono text-slate-400">
                      GST/Tax ID: <span className="font-medium text-slate-700 dark:text-slate-300">{s.tax_id}</span>
                    </p>
                  )}
                </div>
              </div>

              <div className="mt-5 pt-3 border-t border-slate-100 dark:border-white/[0.04]">
                <div className="grid grid-cols-2 gap-2 text-xs mb-3 text-slate-500 dark:text-slate-400 font-mono">
                  <div>
                    <span className="text-[9px] uppercase tracking-wider text-slate-400 block">Products</span>
                    <span className="font-semibold text-xs text-slate-800 dark:text-slate-200">
                      {s.products_supplied_count} Linked
                    </span>
                  </div>
                  <div>
                    <span className="text-[9px] uppercase tracking-wider text-slate-400 block">Orders</span>
                    <span className="font-semibold text-xs text-slate-800 dark:text-slate-200">
                      {s.total_orders_count} Fulfilled
                    </span>
                  </div>
                </div>

                <Button
                  variant="outline"
                  size="sm"
                  className="w-full justify-center"
                  onClick={() => handleOpenProfile(s)}
                >
                  View Profile & Products
                  <ArrowRight className="w-3.5 h-3.5 ml-1" />
                </Button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* ========================================================================= */}
      {/* SUPPLIER PROFILE MODAL / FULL VIEW (SECTIONS A, B, C, D)                   */}
      {/* ========================================================================= */}
      {selectedSupplier && (
        <Modal
          isOpen={Boolean(selectedSupplier)}
          onClose={() => setSelectedSupplier(null)}
          title={`Supplier Profile: ${selectedSupplier.name}`}
          maxWidth="max-w-5xl"
        >
          {loadingDetail ? (
            <div className="py-16 flex justify-center">
              <div className="w-8 h-8 border-4 border-brand-600 border-t-transparent rounded-full animate-spin" />
            </div>
          ) : supplierDetail ? (
            <div className="space-y-6">
              {/* SECTION D: SUPPLIER INSIGHTS (METRIC CARDS) */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
                  <div className="text-[11px] font-bold text-slate-400 uppercase">Products Supplied</div>
                  <div className="text-xl font-black text-slate-900 dark:text-white mt-1">
                    {supplierDetail.products_supplied_count}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Active catalogue links</div>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
                  <div className="text-[11px] font-bold text-slate-400 uppercase">Total Spend</div>
                  <div className="text-xl font-black text-emerald-600 dark:text-emerald-400 mt-1">
                    ${supplierDetail.total_purchased_value.toFixed(2)}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Completed purchase orders</div>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
                  <div className="text-[11px] font-bold text-slate-400 uppercase">Pending Orders</div>
                  <div className="text-xl font-black text-amber-600 dark:text-amber-400 mt-1">
                    {supplierDetail.pending_orders_count}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Awaiting warehouse receipt</div>
                </div>
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-700/60">
                  <div className="text-[11px] font-bold text-slate-400 uppercase">Last Order Date</div>
                  <div className="text-sm font-bold text-slate-800 dark:text-slate-200 mt-2">
                    {supplierDetail.last_purchase_date || 'No orders yet'}
                  </div>
                  <div className="text-[10px] text-slate-400 mt-0.5">Purchase history</div>
                </div>
              </div>

              {/* SECTION A: SUPPLIER OVERVIEW */}
              <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm space-y-3">
                <div className="flex items-center justify-between pb-2 border-b border-slate-100 dark:border-slate-800">
                  <div className="flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-brand-600" />
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                      Overview & Contact Details
                    </span>
                  </div>
                  {canManage && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handleOpenEditSupplier(supplierDetail)}
                      icon={Edit2}
                    >
                      Edit Info
                    </Button>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Company Name</span>
                    <span className="font-bold text-slate-900 dark:text-white">{supplierDetail.name}</span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Contact Person</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">{supplierDetail.contact_person}</span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Primary Phone</span>
                    <span className="font-mono text-slate-800 dark:text-slate-200">{supplierDetail.phone}</span>
                    {supplierDetail.alternate_phone && (
                      <span className="text-slate-400 block text-[10px]">Alt: {supplierDetail.alternate_phone}</span>
                    )}
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Email</span>
                    <span className="text-slate-800 dark:text-slate-200">{supplierDetail.email || 'N/A'}</span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Address</span>
                    <span className="text-slate-800 dark:text-slate-200">
                      {[supplierDetail.address, supplierDetail.city, supplierDetail.state, supplierDetail.postal_code].filter(Boolean).join(', ') || 'N/A'}
                    </span>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase font-bold text-slate-400 block">Tax / GST Number</span>
                    <span className="font-mono font-semibold text-slate-800 dark:text-slate-200">{supplierDetail.tax_id || 'N/A'}</span>
                  </div>
                </div>

                {(supplierDetail.website || supplierDetail.notes) && (
                  <div className="pt-2 border-t border-slate-100 dark:border-slate-800 grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                    {supplierDetail.website && (
                      <div>
                        <span className="text-[10px] uppercase font-bold text-slate-400 block">Website</span>
                        <a href={supplierDetail.website} target="_blank" rel="noreferrer" className="text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1">
                          {supplierDetail.website} <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                    )}
                    {supplierDetail.notes && (
                      <div>
                        <span className="text-[10px] uppercase font-bold text-slate-400 block">Internal Notes</span>
                        <span className="text-slate-600 dark:text-slate-300 italic">{supplierDetail.notes}</span>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* SECTION B: PRODUCTS SUPPLIED BY THIS SUPPLIER */}
              <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 pb-2 border-b border-slate-100 dark:border-slate-800">
                  <div className="flex items-center gap-2">
                    <Package className="w-4 h-4 text-brand-600" />
                    <div>
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                        Products Supplied by {supplierDetail.name} ({supplierDetail.products.length})
                      </h4>
                      <p className="text-[11px] text-slate-400">
                        Products available for purchase orders, supplier product codes, MOQ and lead times.
                      </p>
                    </div>
                  </div>
                  {canManage && (
                    <Button size="sm" onClick={handleOpenLinkProduct} icon={Plus}>
                      Link Product
                    </Button>
                  )}
                </div>

                {supplierDetail.products.length === 0 ? (
                  <div className="py-8 text-center text-slate-400 text-xs">
                    <Package className="w-8 h-8 mx-auto text-slate-300 dark:text-slate-600 mb-1" />
                    No products associated with this supplier yet.
                    {canManage && (
                      <div className="mt-2">
                        <Button size="sm" variant="outline" onClick={handleOpenLinkProduct}>
                          Link First Product
                        </Button>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
                        <tr>
                          <th className="px-4 py-3">Product</th>
                          <th className="px-4 py-3">Category</th>
                          <th className="px-4 py-3">Supplier Code</th>
                          <th className="px-4 py-3">Purchase Price</th>
                          <th className="px-4 py-3">Lead Time</th>
                          <th className="px-4 py-3">MOQ</th>
                          <th className="px-4 py-3">Preferred</th>
                          {canManage && <th className="px-4 py-3 text-right">Actions</th>}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {supplierDetail.products.map((p) => (
                          <tr key={p.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition">
                            <td className="px-4 py-3">
                              <span className="font-bold text-slate-900 dark:text-white block">{p.product_name}</span>
                              <span className="font-mono text-[10px] text-slate-400">{p.product_sku}</span>
                            </td>
                            <td className="px-4 py-3 text-slate-500">{p.category_name}</td>
                            <td className="px-4 py-3 font-mono font-medium text-slate-700 dark:text-slate-300">
                              {p.supplier_product_code || '—'}
                            </td>
                            <td className="px-4 py-3 font-extrabold text-slate-900 dark:text-white">
                              ${p.purchase_price.toFixed(2)}
                            </td>
                            <td className="px-4 py-3 text-slate-600 dark:text-slate-300">
                              {p.lead_time_days} days
                            </td>
                            <td className="px-4 py-3 font-semibold text-slate-700 dark:text-slate-300">
                              {p.minimum_order_quantity} {p.unit}
                            </td>
                            <td className="px-4 py-3">
                              {p.is_preferred ? (
                                <Badge variant="success" size="sm">
                                  ⭐ PREFERRED
                                </Badge>
                              ) : (
                                <button
                                  disabled={!canManage}
                                  onClick={() => handleSetPreferredSupplier(p)}
                                  className="text-[10px] text-slate-400 hover:text-brand-600 dark:hover:text-brand-400 font-semibold"
                                  title="Click to set as preferred supplier"
                                >
                                  Set Preferred
                                </button>
                              )}
                            </td>
                            {canManage && (
                              <td className="px-4 py-3 text-right">
                                <div className="flex items-center justify-end gap-1">
                                  <button
                                    onClick={() => handleOpenEditLink(p)}
                                    title="Edit Purchasing Details"
                                    className="p-1 text-slate-400 hover:text-slate-700 dark:hover:text-slate-200"
                                  >
                                    <Edit2 className="w-3.5 h-3.5" />
                                  </button>
                                  <button
                                    onClick={() => handleUnlinkProduct(p)}
                                    title="Remove Relationship"
                                    className="p-1 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </div>
                              </td>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* SECTION C: PROCUREMENT HISTORY */}
              <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 shadow-sm space-y-3">
                <div className="flex items-center justify-between pb-2 border-b border-slate-100 dark:border-slate-800">
                  <div className="flex items-center gap-2">
                    <Receipt className="w-4 h-4 text-brand-600" />
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                      Procurement & Purchase Order History
                    </span>
                  </div>
                  <Link to="/purchases" className="text-xs text-brand-600 hover:underline font-semibold">
                    Open Purchases Module &rarr;
                  </Link>
                </div>

                {supplierDetail.recent_orders.length === 0 ? (
                  <p className="text-xs text-slate-400 py-4 text-center">
                    No purchase orders recorded for this supplier yet.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 text-slate-500 uppercase font-bold border-b border-slate-200 dark:border-slate-800">
                        <tr>
                          <th className="px-4 py-2.5">PO Number</th>
                          <th className="px-4 py-2.5">Order Date</th>
                          <th className="px-4 py-2.5">Delivery Target</th>
                          <th className="px-4 py-2.5">Total Amount</th>
                          <th className="px-4 py-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {supplierDetail.recent_orders.map((po) => (
                          <tr key={po.id}>
                            <td className="px-4 py-2.5 font-mono font-bold text-slate-900 dark:text-white">
                              {po.po_number}
                            </td>
                            <td className="px-4 py-2.5 text-slate-500">
                              {new Date(po.created_at).toLocaleDateString()}
                            </td>
                            <td className="px-4 py-2.5 text-slate-500">
                              {po.expected_delivery_date || 'N/A'}
                            </td>
                            <td className="px-4 py-2.5 font-bold text-slate-900 dark:text-white">
                              ${po.total_amount.toFixed(2)}
                            </td>
                            <td className="px-4 py-2.5">
                              <Badge
                                variant={
                                  po.status === 'received'
                                    ? 'success'
                                    : po.status === 'partially_received'
                                    ? 'warning'
                                    : 'primary'
                                }
                                size="sm"
                              >
                                {po.status.toUpperCase()}
                              </Badge>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>
            </div>
          ) : null}
        </Modal>
      )}

      {/* ========================================================================= */}
      {/* ADD / EDIT SUPPLIER MODAL (ORGANIZED 4 SECTIONS)                            */}
      {/* ========================================================================= */}
      <Modal
        isOpen={isFormModalOpen}
        onClose={() => setIsFormModalOpen(false)}
        title={isEditing ? `Edit Supplier: ${formData.name}` : 'Register Wholesale Supplier'}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSaveSupplier} className="space-y-4">
          {/* Section 1: Business Information */}
          <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl space-y-3">
            <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">
              1. Business Information
            </span>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Company / Supplier Name *</label>
                <input
                  type="text"
                  required
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="e.g. ABC Distributors Inc."
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Tax / GST Number</label>
                <input
                  type="text"
                  value={formData.tax_id}
                  onChange={(e) => setFormData({ ...formData, tax_id: e.target.value })}
                  placeholder="GSTIN / VAT ID..."
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Website URL</label>
                <input
                  type="url"
                  value={formData.website}
                  onChange={(e) => setFormData({ ...formData, website: e.target.value })}
                  placeholder="https://supplier.com"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Account Status</label>
                <select
                  value={formData.status}
                  onChange={(e) => setFormData({ ...formData, status: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                >
                  <option value="active">Active Vendor</option>
                  <option value="inactive">Inactive / Suspended</option>
                </select>
              </div>
            </div>
          </div>

          {/* Section 2: Contact Information */}
          <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl space-y-3">
            <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">
              2. Contact Information
            </span>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Contact Person *</label>
                <input
                  type="text"
                  required
                  value={formData.contact_person}
                  onChange={(e) => setFormData({ ...formData, contact_person: e.target.value })}
                  placeholder="Marcus Vance"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Primary Phone *</label>
                <input
                  type="text"
                  required
                  value={formData.phone}
                  onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                  placeholder="+1-555-0101"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Alternate Phone</label>
                <input
                  type="text"
                  value={formData.alternate_phone}
                  onChange={(e) => setFormData({ ...formData, alternate_phone: e.target.value })}
                  placeholder="+1-555-0102"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Email Address</label>
              <input
                type="email"
                value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                placeholder="orders@supplier.com"
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
              />
            </div>
          </div>

          {/* Section 3: Address Details */}
          <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl space-y-3">
            <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider">
              3. Address & Warehouse Logistics
            </span>
            <div>
              <label className="block text-xs font-semibold mb-1">Business Address</label>
              <input
                type="text"
                value={formData.address}
                onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                placeholder="Industrial Park, Sector 4, Bay 12"
                className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
              />
            </div>
            <div className="grid grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">City</label>
                <input
                  type="text"
                  value={formData.city}
                  onChange={(e) => setFormData({ ...formData, city: e.target.value })}
                  placeholder="Metropolis"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">State / Province</label>
                <input
                  type="text"
                  value={formData.state}
                  onChange={(e) => setFormData({ ...formData, state: e.target.value })}
                  placeholder="NY"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Postal Code</label>
                <input
                  type="text"
                  value={formData.postal_code}
                  onChange={(e) => setFormData({ ...formData, postal_code: e.target.value })}
                  placeholder="10001"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
          </div>

          {/* Section 4: Notes */}
          <div>
            <label className="block text-xs font-semibold mb-1">Supplier Notes & Agreements</label>
            <textarea
              rows={2}
              value={formData.notes}
              onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
              placeholder="Credit terms (Net 30), delivery instructions..."
              className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
            />
          </div>

          <div className="flex justify-between items-center pt-2">
            {isEditing && (
              formData.status === 'inactive' ? (
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  onClick={() => handleRestoreSupplier({ id: editingSupplierId, name: formData.name })}
                >
                  Reactivate Supplier
                </Button>
              ) : (
                <Button
                  type="button"
                  variant="danger"
                  size="sm"
                  onClick={() => handleDeleteSupplier({ id: editingSupplierId, name: formData.name })}
                >
                  Soft Delete / Deactivate
                </Button>
              )
            )}
            <div className="flex gap-2 ml-auto">
              <Button variant="outline" onClick={() => setIsFormModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={isSavingSupplier}>
                {isSavingSupplier
                  ? (isEditing ? 'Saving Changes...' : 'Registering Supplier...')
                  : (isEditing ? 'Save Changes' : 'Register Supplier')}
              </Button>
            </div>
          </div>
        </form>
      </Modal>

      {/* ========================================================================= */}
      {/* LINK PRODUCT MODAL (EXISTING OR NEW PRODUCT)                              */}
      {/* ========================================================================= */}
      <Modal
        isOpen={isLinkModalOpen}
        onClose={() => setIsLinkModalOpen(false)}
        title={`Link Product to ${selectedSupplier?.name}`}
        maxWidth="max-w-xl"
      >
        <form onSubmit={handleSaveProductLink} className="space-y-4">
          <div className="flex rounded-xl bg-slate-100 dark:bg-slate-800 p-1 text-xs">
            <button
              type="button"
              onClick={() => setLinkMode('existing')}
              className={`flex-1 py-1.5 rounded-lg font-semibold transition ${
                linkMode === 'existing'
                  ? 'bg-white dark:bg-slate-900 text-brand-600 shadow-sm'
                  : 'text-slate-500'
              }`}
            >
              Select Existing Product
            </button>
            <button
              type="button"
              onClick={() => setLinkMode('new')}
              className={`flex-1 py-1.5 rounded-lg font-semibold transition ${
                linkMode === 'new'
                  ? 'bg-white dark:bg-slate-900 text-brand-600 shadow-sm'
                  : 'text-slate-500'
              }`}
            >
              + Create New Product
            </button>
          </div>

          {linkMode === 'existing' ? (
            <div>
              <label className="block text-xs font-semibold mb-1">Select Catalogue Product *</label>
              <select
                required
                value={linkData.product_id}
                onChange={(e) => {
                  const pid = e.target.value;
                  const p = allProducts.find((item) => item.id === parseInt(pid));
                  setLinkData({
                    ...linkData,
                    product_id: pid,
                    purchase_price: p ? p.purchase_price : linkData.purchase_price,
                    supplier_product_code: p ? `SUP-${p.sku}` : '',
                  });
                }}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
              >
                <option value="">Choose a product from catalogue...</option>
                {allProducts.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.sku}) — Standard Cost: ${p.purchase_price.toFixed(2)}
                  </option>
                ))}
              </select>
            </div>
          ) : (
            <div className="space-y-3 p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl">
              <span className="text-[10px] uppercase font-bold text-slate-400">New Product Onboarding</span>
              <div>
                <label className="block text-xs font-semibold mb-1">Product Name *</label>
                <input
                  type="text"
                  required
                  value={linkData.new_product_name}
                  onChange={(e) => setLinkData({ ...linkData, new_product_name: e.target.value })}
                  placeholder="e.g. Extra Virgin Olive Oil 1L"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Category</label>
                  <select
                    value={linkData.new_product_category_id}
                    onChange={(e) => setLinkData({ ...linkData, new_product_category_id: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                  >
                    <option value="">Select Category...</option>
                    {allCategories.map((c) => (
                      <option key={c.id} value={c.id}>{c.name}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">SKU (Optional)</label>
                  <input
                    type="text"
                    value={linkData.new_product_sku}
                    onChange={(e) => setLinkData({ ...linkData, new_product_sku: e.target.value })}
                    placeholder="Auto-generated if empty"
                    className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Retail Selling Price ($)</label>
                <input
                  type="number"
                  step="0.01"
                  value={linkData.new_product_selling_price}
                  onChange={(e) => setLinkData({ ...linkData, new_product_selling_price: e.target.value })}
                  placeholder="e.g. 15.99"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
          )}

          {/* Supplier Purchasing Information */}
          <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl space-y-3">
            <span className="text-[10px] uppercase font-bold text-slate-400">
              Purchasing & Supply Parameters
            </span>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Supplier Product Code / SKU</label>
                <input
                  type="text"
                  value={linkData.supplier_product_code}
                  onChange={(e) => setLinkData({ ...linkData, supplier_product_code: e.target.value })}
                  placeholder="e.g. ABC-OIL-99"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-mono"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Supplier Purchase Price ($) *</label>
                <input
                  type="number"
                  step="0.01"
                  required
                  value={linkData.purchase_price}
                  onChange={(e) => setLinkData({ ...linkData, purchase_price: e.target.value })}
                  placeholder="10.50"
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 font-bold"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Lead Time (Days)</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={linkData.lead_time_days}
                  onChange={(e) => setLinkData({ ...linkData, lead_time_days: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Minimum Order Qty (MOQ)</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={linkData.minimum_order_quantity}
                  onChange={(e) => setLinkData({ ...linkData, minimum_order_quantity: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>

            <div className="flex items-center gap-2 pt-1">
              <input
                type="checkbox"
                id="is_preferred_check"
                checked={linkData.is_preferred}
                onChange={(e) => setLinkData({ ...linkData, is_preferred: e.target.checked })}
                className="w-4 h-4 rounded text-brand-600 focus:ring-brand-500"
              />
              <label htmlFor="is_preferred_check" className="text-xs font-bold text-slate-700 dark:text-slate-300 cursor-pointer">
                Set as Preferred Supplier for this product
              </label>
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setIsLinkModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSavingLink}>
              {isSavingLink ? 'Saving Relationship...' : 'Save Relationship'}
            </Button>
          </div>
        </form>
      </Modal>

      {/* ========================================================================= */}
      {/* EDIT PURCHASING DETAILS MODAL                                             */}
      {/* ========================================================================= */}
      {editingLink && (
        <Modal
          isOpen={isEditLinkModalOpen}
          onClose={() => setIsEditLinkModalOpen(false)}
          title={`Edit Supply Details: ${editingLink.product_name}`}
          maxWidth="max-w-md"
        >
          <form onSubmit={handleUpdateProductLink} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold mb-1">Supplier Product Code</label>
              <input
                type="text"
                value={linkData.supplier_product_code}
                onChange={(e) => setLinkData({ ...linkData, supplier_product_code: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-mono"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Supplier Purchase Price ($)</label>
              <input
                type="number"
                step="0.01"
                required
                value={linkData.purchase_price}
                onChange={(e) => setLinkData({ ...linkData, purchase_price: e.target.value })}
                className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 font-bold"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold mb-1">Lead Time (Days)</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={linkData.lead_time_days}
                  onChange={(e) => setLinkData({ ...linkData, lead_time_days: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Minimum Order Qty</label>
                <input
                  type="number"
                  min="1"
                  required
                  value={linkData.minimum_order_quantity}
                  onChange={(e) => setLinkData({ ...linkData, minimum_order_quantity: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700"
                />
              </div>
            </div>
            <div className="flex items-center gap-2 pt-1">
              <input
                type="checkbox"
                id="edit_is_preferred_check"
                checked={linkData.is_preferred}
                onChange={(e) => setLinkData({ ...linkData, is_preferred: e.target.checked })}
                className="w-4 h-4 rounded text-brand-600 focus:ring-brand-500"
              />
              <label htmlFor="edit_is_preferred_check" className="text-xs font-bold text-slate-700 dark:text-slate-300 cursor-pointer">
                Set as Preferred Supplier
              </label>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="outline" onClick={() => setIsEditLinkModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={isSavingEditLink}>
                {isSavingEditLink ? 'Updating Details...' : 'Update Details'}
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};
