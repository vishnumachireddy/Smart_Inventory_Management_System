import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  X,
  Calendar,
  CheckCircle2,
  AlertTriangle,
  AlertOctagon,
  Info,
  DollarSign,
  ArrowUpRight,
  ArrowDownRight,
  RefreshCw,
  ShoppingCart,
  Package,
  Truck,
  History,
  ExternalLink,
  Clock,
  Layers,
  FileText,
} from 'lucide-react';
import api from '../../services/api';

export const ActivityDrawer = ({
  isOpen,
  onClose,
  targetDate,
  categoryId,
  productId,
}) => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('summary');
  const [loading, setLoading] = useState(false);
  const [detailData, setDetailData] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!isOpen || !targetDate) {
      setDetailData(null);
      return;
    }

    const fetchDetail = async () => {
      setLoading(true);
      setError(null);
      try {
        const params = {};
        if (categoryId) params.category_id = categoryId;
        if (productId) params.product_id = productId;

        const res = await api.get(`/inventory/activity-calendar/${targetDate}`, { params });
        setDetailData(res.data);
      } catch (err) {
        console.error('Failed to load day detail:', err);
        setError(err.response?.data?.detail || 'Failed to load date activity detail.');
      } finally {
        setLoading(false);
      }
    };

    fetchDetail();
  }, [isOpen, targetDate, categoryId, productId]);

  if (!isOpen) return null;

  // Format header date
  const formattedDate = targetDate
    ? new Date(`${targetDate}T00:00:00`).toLocaleDateString('en-US', {
        weekday: 'long',
        year: 'numeric',
        month: 'long',
        day: 'numeric',
      })
    : '';

  const statusConfigs = {
    healthy: {
      badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/80',
      icon: CheckCircle2,
      label: 'Healthy Stock Buffer',
    },
    warning: {
      badge: 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 border-amber-200 dark:border-amber-800/80',
      icon: AlertTriangle,
      label: 'Approaching Reorder Point',
    },
    critical: {
      badge: 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300 border-rose-200 dark:border-rose-800/80',
      icon: AlertOctagon,
      label: 'Critical / Expired or Stockout',
    },
    no_activity: {
      badge: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-200 dark:border-slate-700',
      icon: Info,
      label: 'No Movement Recorded',
    },
  };

  const statusStyle = detailData
    ? statusConfigs[detailData.status] || statusConfigs.no_activity
    : statusConfigs.no_activity;
  const StatusIcon = statusStyle.icon;

  return (
    <div className="fixed inset-0 z-50 overflow-hidden flex justify-end">
      {/* Backdrop */}
      <div
        onClick={onClose}
        className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm transition-opacity"
      />

      {/* Slide-over panel */}
      <div className="relative w-full max-w-2xl bg-white dark:bg-slate-900 shadow-2xl h-full flex flex-col z-10 animate-in slide-in-from-right duration-200 border-l border-slate-200 dark:border-slate-800">
        {/* Header */}
        <div className="px-6 py-5 border-b border-slate-100 dark:border-slate-800 flex items-start justify-between bg-slate-50/50 dark:bg-slate-900/50">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-slate-400 uppercase tracking-wider">
              <Calendar className="w-3.5 h-3.5" />
              <span>Daily Inventory Audit</span>
            </div>
            <h2 className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
              {formattedDate}
            </h2>
            {detailData && (
              <div className="flex items-center gap-2 mt-2">
                <span
                  className={`inline-flex items-center gap-1.5 text-xs font-bold px-2.5 py-0.5 rounded-full border ${statusStyle.badge}`}
                >
                  <StatusIcon className="w-3.5 h-3.5" />
                  {statusStyle.label}
                </span>
                <span className="text-xs text-slate-400">
                  Store: <strong className="text-slate-700 dark:text-slate-200">{detailData.store_name}</strong>
                </span>
              </div>
            )}
          </div>

          <button
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation Tabs */}
        {detailData && (
          <div className="flex items-center gap-1 px-4 border-b border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-semibold overflow-x-auto no-scrollbar">
            <button
              onClick={() => setActiveTab('summary')}
              className={`py-2.5 px-2.5 border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                activeTab === 'summary'
                  ? 'border-brand-600 text-brand-600 dark:text-brand-400 font-bold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              Overview
            </button>
            <button
              onClick={() => setActiveTab('sales')}
              className={`py-2.5 px-2.5 border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                activeTab === 'sales'
                  ? 'border-brand-600 text-brand-600 dark:text-brand-400 font-bold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              <ShoppingCart className="w-3.5 h-3.5" />
              Sales Outflow ({detailData.sales?.length || 0})
            </button>
            <button
              onClick={() => setActiveTab('receiving')}
              className={`py-2.5 px-2.5 border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                activeTab === 'receiving'
                  ? 'border-brand-600 text-brand-600 dark:text-brand-400 font-bold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              <Truck className="w-3.5 h-3.5" />
              Inflow ({detailData.receiving?.length || 0})
            </button>
            <button
              onClick={() => setActiveTab('expiry')}
              className={`py-2.5 px-2.5 border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                activeTab === 'expiry'
                  ? 'border-brand-600 text-brand-600 dark:text-brand-400 font-bold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              <AlertOctagon className="w-3.5 h-3.5" />
              Waste ({detailData.expiries?.length || 0})
            </button>
            <button
              onClick={() => setActiveTab('movements')}
              className={`py-2.5 px-2.5 border-b-2 transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                activeTab === 'movements'
                  ? 'border-brand-600 text-brand-600 dark:text-brand-400 font-bold'
                  : 'border-transparent text-slate-500 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              <History className="w-3.5 h-3.5" />
              Audit Ledger ({detailData.movements?.length || 0})
            </button>
          </div>
        )}

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {loading && (
            <div className="py-20 flex flex-col items-center justify-center space-y-3">
              <div className="w-8 h-8 border-3 border-brand-600 border-t-transparent rounded-full animate-spin" />
              <p className="text-sm text-slate-400">Reconstructing daily inventory ledger...</p>
            </div>
          )}

          {error && (
            <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-rose-700 dark:text-rose-300 text-sm">
              {error}
            </div>
          )}

          {!loading && detailData && (
            <>
              {/* TAB 1: SUMMARY & RECONCILIATION */}
              {activeTab === 'summary' && (
                <div className="space-y-6">
                  {/* Summary Metric Cards */}
                  <div className="grid grid-cols-3 gap-3">
                    <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-100 dark:border-slate-800">
                      <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        Opening Stock
                      </div>
                      <div className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                        {detailData.opening_stock.toLocaleString()}{' '}
                        <span className="text-xs font-normal text-slate-400">units</span>
                      </div>
                    </div>

                    <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-100 dark:border-slate-800">
                      <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        Closing Stock
                      </div>
                      <div className="text-xl font-extrabold text-brand-600 dark:text-brand-400 mt-1">
                        {detailData.closing_stock.toLocaleString()}{' '}
                        <span className="text-xs font-normal text-slate-400">units</span>
                      </div>
                    </div>

                    <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-100 dark:border-slate-800">
                      <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider">
                        Est. Valuation
                      </div>
                      <div className="text-xl font-extrabold text-emerald-600 dark:text-emerald-400 mt-1">
                        ${(detailData.stock_value || 0).toLocaleString(undefined, {
                          minimumFractionDigits: 2,
                          maximumFractionDigits: 2,
                        })}
                      </div>
                    </div>
                  </div>

                  {/* Flow Breakdown Strip */}
                  <div className="grid grid-cols-4 gap-2.5">
                    <div className="p-3 rounded-xl bg-emerald-50/50 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/40">
                      <div className="flex items-center gap-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
                        <ArrowUpRight className="w-3.5 h-3.5" />
                        Received
                      </div>
                      <div className="text-lg font-extrabold text-emerald-800 dark:text-emerald-200 mt-0.5">
                        +{detailData.received}
                      </div>
                    </div>

                    <div className="p-3 rounded-xl bg-indigo-50/50 dark:bg-indigo-950/20 border border-indigo-100 dark:border-indigo-900/40">
                      <div className="flex items-center gap-1 text-[11px] font-bold text-indigo-700 dark:text-indigo-300">
                        <ArrowDownRight className="w-3.5 h-3.5" />
                        Sold
                      </div>
                      <div className="text-lg font-extrabold text-indigo-800 dark:text-indigo-200 mt-0.5">
                        -{detailData.sold}
                      </div>
                    </div>

                    <div className="p-3 rounded-xl bg-rose-50/50 dark:bg-rose-950/20 border border-rose-100 dark:border-rose-900/40">
                      <div className="flex items-center gap-1 text-[11px] font-bold text-rose-700 dark:text-rose-300">
                        <AlertOctagon className="w-3.5 h-3.5" />
                        Expired
                      </div>
                      <div className="text-lg font-extrabold text-rose-800 dark:text-rose-200 mt-0.5">
                        -{detailData.expired}
                      </div>
                    </div>

                    <div className="p-3 rounded-xl bg-amber-50/50 dark:bg-amber-950/20 border border-amber-100 dark:border-amber-900/40">
                      <div className="flex items-center gap-1 text-[11px] font-bold text-amber-700 dark:text-amber-300">
                        <RefreshCw className="w-3.5 h-3.5" />
                        Adjustments
                      </div>
                      <div className="text-lg font-extrabold text-amber-800 dark:text-amber-200 mt-0.5">
                        {detailData.adjustments >= 0 ? `+${detailData.adjustments}` : detailData.adjustments}
                      </div>
                    </div>
                  </div>

                  {/* Mathematical Reconciliation Box */}
                  <div className="p-5 rounded-2xl bg-gradient-to-br from-slate-900 to-slate-800 text-white shadow-lg space-y-3">
                    <div className="flex items-center justify-between border-b border-slate-700/80 pb-2.5">
                      <div className="flex items-center gap-2">
                        <FileText className="w-4 h-4 text-brand-400" />
                        <span className="font-bold text-sm">Immutable Ledger Reconciliation</span>
                      </div>
                      {detailData.reconciliation_verified ? (
                        <span className="inline-flex items-center gap-1 text-xs font-bold text-emerald-400 bg-emerald-950/60 px-2 py-0.5 rounded-full border border-emerald-800/60">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Verified
                        </span>
                      ) : (
                        <span className="text-xs font-bold text-amber-400">Unbalanced</span>
                      )}
                    </div>

                    <div className="bg-slate-950/60 rounded-xl p-3 font-mono text-xs text-brand-200">
                      {detailData.reconciliation_formula}
                    </div>

                    <p className="text-xs text-slate-300 leading-relaxed">
                      Reconciliation verifies that historical stock movements balance with absolute
                      precision. All sales, purchase receipts, customer returns, and damage write-offs
                      are recorded in immutable ledger rows.
                    </p>
                  </div>

                  {/* Status Diagnostic Notes */}
                  {detailData.status_reasons && detailData.status_reasons.length > 0 && (
                    <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800 space-y-2">
                      <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                        Health Diagnosis
                      </h4>
                      <ul className="space-y-1 text-xs text-slate-600 dark:text-slate-300">
                        {detailData.status_reasons.map((reason, idx) => (
                          <li key={idx} className="flex items-center gap-2">
                            <span className="w-1.5 h-1.5 rounded-full bg-brand-500" />
                            <span>{reason}</span>
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              {/* TAB 2: SALES OUTFLOW */}
              {activeTab === 'sales' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Customer Invoices & Outflow ({detailData.sales?.length || 0})
                    </h3>
                    <button
                      onClick={() => navigate('/sales')}
                      className="text-xs text-brand-600 hover:text-brand-700 font-semibold flex items-center gap-1"
                    >
                      View All Sales <ExternalLink className="w-3 h-3" />
                    </button>
                  </div>

                  {detailData.sales?.length === 0 ? (
                    <div className="text-center py-12 text-slate-400 text-sm italic bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
                      No sales transactions recorded on this date.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {detailData.sales.map((item, idx) => (
                        <div
                          key={idx}
                          className="p-3.5 rounded-xl border border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-brand-500/40 transition-colors flex items-center justify-between"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-xs font-bold text-brand-600 dark:text-brand-400">
                                {item.invoice_number}
                              </span>
                              <span className="text-xs text-slate-400">•</span>
                              <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                                {item.customer_name}
                              </span>
                            </div>
                            <div className="font-semibold text-sm text-slate-900 dark:text-white mt-1">
                              {item.product_name}
                            </div>
                            <div className="text-xs text-slate-400 mt-0.5">
                              SKU: {item.sku} • {item.time_str}
                            </div>
                          </div>

                          <div className="text-right">
                            <div className="text-sm font-extrabold text-indigo-600 dark:text-indigo-400">
                              -{item.quantity} units
                            </div>
                            <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mt-0.5">
                              ${item.unit_price.toFixed(2)} / ea
                            </div>
                            <div className="text-xs font-bold text-slate-900 dark:text-white mt-0.5">
                              Total: ${item.total_price.toFixed(2)}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* TAB 3: RECEIVING INFLOW */}
              {activeTab === 'receiving' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Purchase Receipts & Inbound Inflow ({detailData.receiving?.length || 0})
                    </h3>
                    <button
                      onClick={() => navigate('/purchases')}
                      className="text-xs text-brand-600 hover:text-brand-700 font-semibold flex items-center gap-1"
                    >
                      View Purchase Orders <ExternalLink className="w-3 h-3" />
                    </button>
                  </div>

                  {detailData.receiving?.length === 0 ? (
                    <div className="text-center py-12 text-slate-400 text-sm italic bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
                      No inbound goods receipts recorded on this date.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {detailData.receiving.map((item, idx) => (
                        <div
                          key={idx}
                          className="p-3.5 rounded-xl border border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900 hover:border-emerald-500/40 transition-colors flex items-center justify-between"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-xs font-bold text-emerald-600 dark:text-emerald-400">
                                {item.po_number || item.receipt_number}
                              </span>
                              <span className="text-xs text-slate-400">•</span>
                              <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
                                {item.supplier_name}
                              </span>
                            </div>
                            <div className="font-semibold text-sm text-slate-900 dark:text-white mt-1">
                              {item.product_name}
                            </div>
                            <div className="text-xs text-slate-400 mt-0.5 flex items-center gap-2">
                              <span>Batch: <strong>{item.batch_number || 'Default'}</strong></span>
                              {item.expiry_date && <span>• Exp: {item.expiry_date}</span>}
                            </div>
                          </div>

                          <div className="text-right">
                            <div className="text-sm font-extrabold text-emerald-600 dark:text-emerald-400">
                              +{item.quantity} units
                            </div>
                            <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mt-0.5">
                              Cost: ${item.unit_cost.toFixed(2)}
                            </div>
                            <div className="text-xs text-slate-400 mt-0.5">{item.time_str}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* TAB 4: EXPIRY / WASTE */}
              {activeTab === 'expiry' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Expiry & Spoilage Write-offs ({detailData.expiries?.length || 0})
                    </h3>
                    <button
                      onClick={() => navigate('/batches')}
                      className="text-xs text-brand-600 hover:text-brand-700 font-semibold flex items-center gap-1"
                    >
                      View Batches & FEFO <ExternalLink className="w-3 h-3" />
                    </button>
                  </div>

                  {detailData.expiries?.length === 0 ? (
                    <div className="text-center py-12 text-slate-400 text-sm italic bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
                      No expired or damaged inventory write-offs on this date.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {detailData.expiries.map((item, idx) => (
                        <div
                          key={idx}
                          className="p-3.5 rounded-xl border border-rose-100 dark:border-rose-900/40 bg-rose-50/20 dark:bg-rose-950/10 flex items-center justify-between"
                        >
                          <div>
                            <div className="font-semibold text-sm text-slate-900 dark:text-white">
                              {item.product_name}
                            </div>
                            <div className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                              Batch: <strong>{item.batch_number}</strong> • SKU: {item.sku}
                            </div>
                            <div className="text-xs text-rose-600 dark:text-rose-400 mt-1 italic">
                              "{item.reason}"
                            </div>
                          </div>

                          <div className="text-right">
                            <div className="text-sm font-extrabold text-rose-600 dark:text-rose-400">
                              -{item.quantity} units
                            </div>
                            <div className="text-xs font-medium text-slate-500 mt-0.5">
                              Est. Loss: ${(item.quantity * item.unit_cost).toFixed(2)}
                            </div>
                            <div className="text-xs text-slate-400 mt-0.5">{item.time_str}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* TAB 5: AUDIT LEDGER */}
              {activeTab === 'movements' && (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Stock Movement Ledger Records ({detailData.movements?.length || 0})
                    </h3>
                    <button
                      onClick={() => navigate('/movements')}
                      className="text-xs text-brand-600 hover:text-brand-700 font-semibold flex items-center gap-1"
                    >
                      Open Full Ledger <ExternalLink className="w-3 h-3" />
                    </button>
                  </div>

                  {detailData.movements?.length === 0 ? (
                    <div className="text-center py-12 text-slate-400 text-sm italic bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800">
                      No ledger transactions logged on this date.
                    </div>
                  ) : (
                    <div className="space-y-2">
                      {detailData.movements.map((item, idx) => (
                        <div
                          key={idx}
                          className="p-3.5 rounded-xl border border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900 flex items-center justify-between text-xs"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-mono uppercase font-bold text-[10px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                                {item.movement_type}
                              </span>
                              {item.reference_id && (
                                <span className="font-mono text-slate-500">
                                  Ref: {item.reference_id}
                                </span>
                              )}
                            </div>
                            <div className="font-bold text-slate-900 dark:text-white text-sm mt-1">
                              {item.product_name}
                            </div>
                            {item.notes && (
                              <div className="text-slate-400 italic mt-0.5">{item.notes}</div>
                            )}
                          </div>

                          <div className="text-right">
                            <div
                              className={`font-extrabold text-sm ${
                                item.quantity > 0
                                  ? 'text-emerald-600'
                                  : item.quantity < 0
                                  ? 'text-indigo-600'
                                  : 'text-slate-500'
                              }`}
                            >
                              {item.quantity > 0 ? `+${item.quantity}` : item.quantity} units
                            </div>
                            <div className="text-slate-400 mt-0.5">
                              {item.previous_quantity} &rarr; {item.new_quantity}
                            </div>
                            <div className="text-[11px] text-slate-400 mt-0.5">{item.time_str}</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
