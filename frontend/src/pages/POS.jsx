import React, { useState, useEffect } from 'react';
import {
  ShoppingCart,
  Search,
  Plus,
  Minus,
  Trash2,
  CheckCircle2,
  Receipt,
  CreditCard,
  Banknote,
  QrCode,
  ArrowRight,
  Printer,
  Package,
} from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';

export const POS = () => {
  const [products, setProducts] = useState([]);
  const [cart, setCart] = useState([]);
  const [search, setSearch] = useState('');
  const [customerName, setCustomerName] = useState('Walk-in Customer');
  const [paymentMethod, setPaymentMethod] = useState('cash');
  const [loading, setLoading] = useState(false);
  const [completedSale, setCompletedSale] = useState(null);
  const [isReceiptModalOpen, setIsReceiptModalOpen] = useState(false);

  useEffect(() => {
    const loadProducts = async () => {
      try {
        const res = await api.get('/products?stock=in_stock&limit=100');
        setProducts(res.data);
      } catch (err) {
        console.error('Failed to load POS catalog:', err);
      }
    };
    loadProducts();
  }, []);

  const addToCart = (product) => {
    setCart((prev) => {
      const existing = prev.find((item) => item.product_id === product.id);
      if (existing) {
        if (existing.quantity >= product.quantity_available) {
          alert(`Cannot exceed available stock (${product.quantity_available}) for ${product.name}`);
          return prev;
        }
        return prev.map((item) =>
          item.product_id === product.id ? { ...item, quantity: item.quantity + 1 } : item
        );
      }
      return [
        ...prev,
        {
          product_id: product.id,
          name: product.name,
          sku: product.sku,
          unit_price: product.selling_price,
          unit: product.unit,
          quantity: 1,
          discount: 0,
          max_available: product.quantity_available,
        },
      ];
    });
  };

  const updateQuantity = (productId, delta) => {
    setCart((prev) =>
      prev
        .map((item) => {
          if (item.product_id === productId) {
            const newQty = item.quantity + delta;
            if (newQty <= 0) return null;
            if (newQty > item.max_available) {
              alert(`Only ${item.max_available} units available in stock.`);
              return item;
            }
            return { ...item, quantity: newQty };
          }
          return item;
        })
        .filter(Boolean)
    );
  };

  const removeFromCart = (productId) => {
    setCart((prev) => prev.filter((item) => item.product_id !== productId));
  };

  const subtotal = cart.reduce((acc, item) => acc + item.quantity * item.unit_price, 0);
  const tax = subtotal * 0.08;
  const total = subtotal + tax;

  const handleCheckout = async () => {
    if (cart.length === 0) return;
    setLoading(true);
    try {
      const payload = {
        customer_name: customerName,
        payment_method: paymentMethod,
        items: cart.map((i) => ({
          product_id: i.product_id,
          quantity: i.quantity,
          unit_price: i.unit_price,
          discount: 0,
        })),
      };

      const res = await api.post('/sales/checkout', payload);
      setCompletedSale(res.data);
      setIsReceiptModalOpen(true);
      setCart([]);
      setCustomerName('Walk-in Customer');

      // Refresh product stock balances
      const prodRes = await api.get('/products?stock=in_stock&limit=100');
      setProducts(prodRes.data);
    } catch (err) {
      alert(err.response?.data?.detail || 'Checkout failed. Please check batch allocations.');
    } finally {
      setLoading(false);
    }
  };

  const filteredProducts = products.filter(
    (p) =>
      p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.sku.toLowerCase().includes(search.toLowerCase()) ||
      (p.barcode && p.barcode.includes(search))
  );

  return (
    <div className="h-[calc(100vh-6.5rem)] flex flex-col lg:flex-row gap-5 font-sans">
      {/* Left: Product Catalog Grid */}
      <div className="flex-1 flex flex-col bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl p-5 overflow-hidden shadow-subtle">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100 dark:border-white/[0.06]">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold tracking-tight text-slate-900 dark:text-white">
                POS Billing Terminal
              </h2>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200/60 dark:border-emerald-800/40">
                FEFO AUTONOMOUS
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-0.5">
              Available catalog SKUs with automatic oldest-batch allocation
            </p>
          </div>

          <div className="relative w-full sm:w-72">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Scan barcode or type SKU/Name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-4 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] focus:border-slate-400 dark:focus:border-white/[0.2] focus:bg-white dark:focus:bg-obsidian-900 focus:outline-none transition text-slate-900 dark:text-white"
            />
          </div>
        </div>

        {/* Product Cards */}
        <div className="flex-1 overflow-y-auto grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-3 py-4 pr-1">
          {filteredProducts.map((p) => (
            <button
              key={p.id}
              onClick={() => addToCart(p)}
              className="p-3 rounded-lg border border-slate-200/80 dark:border-white/[0.06] hover:border-slate-300 dark:hover:border-white/[0.15] bg-white dark:bg-obsidian-900 hover:bg-slate-50 dark:hover:bg-obsidian-850 transition text-left flex flex-col justify-between group shadow-subtle"
            >
              <div>
                <span className="text-[10px] text-slate-400 font-mono block">{p.sku}</span>
                <h4 className="text-xs font-semibold text-slate-900 dark:text-white mt-1 line-clamp-2">
                  {p.name}
                </h4>
              </div>
              <div className="mt-3 pt-2 border-t border-slate-100 dark:border-white/[0.04] flex items-center justify-between">
                <span className="text-xs font-bold font-mono text-slate-950 dark:text-white tabular-nums">
                  ${p.selling_price.toFixed(2)}
                </span>
                <span className="text-[10px] font-mono text-slate-500 dark:text-slate-400">
                  {p.quantity_available} {p.unit}
                </span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Right: Cart & Register Receipt Tape */}
      <div className="w-full lg:w-96 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl p-5 flex flex-col justify-between shadow-subtle">
        <div>
          <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-white/[0.06]">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">Register Order</h3>
              <p className="text-xs font-medium text-slate-900 dark:text-white mt-0.5">{customerName}</p>
            </div>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-100 dark:bg-obsidian-800 text-slate-700 dark:text-slate-300">
              {cart.reduce((a, b) => a + b.quantity, 0)} Items
            </span>
          </div>

          {/* Cart items list */}
          <div className="my-3 max-h-[38vh] overflow-y-auto space-y-2 pr-1 divide-y divide-slate-100 dark:divide-white/[0.04]">
            {cart.length === 0 ? (
              <div className="py-16 text-center text-slate-400 text-xs font-mono">
                Click products to add to current ticket.
              </div>
            ) : (
              cart.map((item) => (
                <div key={item.product_id} className="pt-2 flex items-center justify-between">
                  <div className="truncate flex-1 pr-2">
                    <p className="text-xs font-medium text-slate-900 dark:text-slate-100 truncate">{item.name}</p>
                    <p className="text-[10px] text-slate-400 font-mono">${item.unit_price.toFixed(2)} / {item.unit}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="flex items-center border border-slate-200 dark:border-white/[0.08] rounded-md overflow-hidden bg-slate-50 dark:bg-obsidian-850">
                      <button
                        onClick={() => updateQuantity(item.product_id, -1)}
                        className="px-2 py-0.5 text-xs hover:bg-slate-200 dark:hover:bg-obsidian-800 transition"
                      >
                        -
                      </button>
                      <span className="px-2 py-0.5 text-xs font-mono font-semibold">{item.quantity}</span>
                      <button
                        onClick={() => updateQuantity(item.product_id, 1)}
                        className="px-2 py-0.5 text-xs hover:bg-slate-200 dark:hover:bg-obsidian-800 transition"
                      >
                        +
                      </button>
                    </div>
                    <button
                      onClick={() => removeFromCart(item.product_id)}
                      className="p-1 text-slate-400 hover:text-rose-600 transition"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Totals & Settlement */}
        <div className="pt-3 border-t border-slate-100 dark:border-white/[0.06] space-y-3 font-mono">
          <div className="space-y-1 text-xs">
            <div className="flex justify-between text-slate-500">
              <span>Subtotal</span>
              <span className="tabular-nums text-slate-900 dark:text-white">${subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-slate-500">
              <span>Tax (8%)</span>
              <span className="tabular-nums text-slate-900 dark:text-white">${tax.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-sm font-bold text-slate-950 dark:text-white pt-2 border-t border-slate-100 dark:border-white/[0.06]">
              <span>Total Due</span>
              <span className="tabular-nums">${total.toFixed(2)}</span>
            </div>
          </div>

          <div>
            <label className="text-[10px] font-mono uppercase tracking-wider text-slate-400 block mb-1">
              Payment Method
            </label>
            <div className="grid grid-cols-3 gap-1.5 font-sans">
              <button
                type="button"
                onClick={() => setPaymentMethod('cash')}
                className={`py-1.5 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 transition border ${
                  paymentMethod === 'cash'
                    ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 border-transparent font-semibold'
                    : 'bg-slate-50 dark:bg-obsidian-850 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-white/[0.08]'
                }`}
              >
                <Banknote className="w-3.5 h-3.5" /> Cash
              </button>
              <button
                type="button"
                onClick={() => setPaymentMethod('card')}
                className={`py-1.5 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 transition border ${
                  paymentMethod === 'card'
                    ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 border-transparent font-semibold'
                    : 'bg-slate-50 dark:bg-obsidian-850 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-white/[0.08]'
                }`}
              >
                <CreditCard className="w-3.5 h-3.5" /> Card
              </button>
              <button
                type="button"
                onClick={() => setPaymentMethod('upi')}
                className={`py-1.5 rounded-lg text-xs font-medium flex items-center justify-center gap-1.5 transition border ${
                  paymentMethod === 'upi'
                    ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 border-transparent font-semibold'
                    : 'bg-slate-50 dark:bg-obsidian-850 text-slate-600 dark:text-slate-400 border-slate-200 dark:border-white/[0.08]'
                }`}
              >
                <QrCode className="w-3.5 h-3.5" /> UPI
              </button>
            </div>
          </div>

          <Button
            onClick={handleCheckout}
            loading={loading}
            disabled={cart.length === 0}
            className="w-full py-2.5 text-xs font-semibold font-sans mt-1"
          >
            Settle FEFO Transaction (${total.toFixed(2)})
          </Button>
        </div>
      </div>

      {/* Printable Receipt Modal */}
      {completedSale && (
        <Modal
          isOpen={isReceiptModalOpen}
          onClose={() => setIsReceiptModalOpen(false)}
          title="Sales Invoice Receipt"
          maxWidth="max-w-sm"
        >
          <div className="space-y-4 font-mono text-xs">
            <div className="text-center pb-3 border-b border-dashed border-slate-300 dark:border-obsidian-700">
              <h2 className="text-sm font-bold font-sans">StockSense Central Supermarket</h2>
              <p className="text-[10px] text-slate-400">Store Scope: STR-01</p>
              <p className="text-[11px] font-bold mt-1 text-emerald-600 dark:text-emerald-400">
                INVOICE #{completedSale.invoice_number}
              </p>
              <p className="text-[10px] text-slate-400">{new Date(completedSale.created_at).toLocaleString()}</p>
            </div>

            <div className="divide-y divide-dashed divide-slate-200 dark:divide-obsidian-800">
              {completedSale.items.map((it) => (
                <div key={it.id} className="py-1.5 flex justify-between">
                  <div>
                    <span className="font-semibold">{it.product_name}</span>
                    <span className="text-[10px] text-slate-400 block">
                      {it.quantity} x ${it.unit_price.toFixed(2)} (FEFO Batches allocated)
                    </span>
                  </div>
                  <span className="font-semibold tabular-nums">${it.total_price.toFixed(2)}</span>
                </div>
              ))}
            </div>

            <div className="pt-2 border-t border-dashed border-slate-300 dark:border-obsidian-700 space-y-1">
              <div className="flex justify-between text-slate-500">
                <span>Subtotal:</span>
                <span className="tabular-nums">${completedSale.subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-500">
                <span>Tax (8%):</span>
                <span className="tabular-nums">${completedSale.tax_amount.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-sm font-bold pt-1 text-slate-900 dark:text-white">
                <span>Total Paid ({completedSale.payment_method.toUpperCase()}):</span>
                <span className="tabular-nums">${completedSale.total_amount.toFixed(2)}</span>
              </div>
            </div>

            <div className="text-center pt-3 text-[10px] text-slate-400">
              Audited & settled on autonomous FEFO ledger.
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button onClick={() => window.print()} variant="outline" size="sm">
                <Printer className="w-3.5 h-3.5 mr-1" />
                Print
              </Button>
              <Button onClick={() => setIsReceiptModalOpen(false)} size="sm">
                Close
              </Button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
};
