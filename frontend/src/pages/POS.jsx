import React, { useState, useEffect } from 'react';
import { ShoppingCart, Search, Plus, Minus, Trash2, CheckCircle2, Receipt, CreditCard, Banknote, QrCode } from 'lucide-react';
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
          alert(`Cannot add more than available stock (${product.quantity_available}) for ${product.name}`);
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
    <div className="h-[calc(100vh-6rem)] flex flex-col lg:flex-row gap-6">
      {/* Left: Product Grid & Search */}
      <div className="flex-1 flex flex-col bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 overflow-hidden">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <ShoppingCart className="w-5 h-5 text-brand-600" />
            Product Catalog
          </h2>
          <div className="relative w-72">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Scan barcode or type SKU/Name..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-4 py-2 rounded-xl text-xs bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 focus:outline-none focus:border-brand-500"
            />
          </div>
        </div>

        <div className="flex-1 overflow-y-auto grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4 p-1">
          {filteredProducts.map((p) => (
            <button
              key={p.id}
              onClick={() => addToCart(p)}
              className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 hover:border-brand-500 dark:hover:border-brand-500 bg-slate-50/50 dark:bg-slate-800/30 hover:bg-white dark:hover:bg-slate-800 transition text-left flex flex-col justify-between group shadow-sm"
            >
              <div>
                <span className="text-[10px] text-slate-400 font-mono block">{p.sku}</span>
                <h4 className="text-xs font-bold text-slate-900 dark:text-white mt-0.5 line-clamp-2 group-hover:text-brand-600 transition">
                  {p.name}
                </h4>
              </div>
              <div className="mt-4 flex items-center justify-between">
                <span className="text-sm font-extrabold text-slate-900 dark:text-white">
                  ${p.selling_price.toFixed(2)}
                </span>
                <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 font-semibold">
                  {p.quantity_available} {p.unit}
                </span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Right: Cart & Checkout Summary */}
      <div className="w-full lg:w-96 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 flex flex-col justify-between shadow-xl">
        <div>
          <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">Current Cart</h3>
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-brand-50 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
              {cart.reduce((a, b) => a + b.quantity, 0)} Items
            </span>
          </div>

          {/* Cart items list */}
          <div className="my-4 max-h-[36vh] overflow-y-auto space-y-3 pr-1">
            {cart.length === 0 ? (
              <div className="py-12 text-center text-slate-400 text-xs">
                Scan or click catalog products to add to cart.
              </div>
            ) : (
              cart.map((item) => (
                <div key={item.product_id} className="p-3 rounded-xl bg-slate-50 dark:bg-slate-800/40 border border-slate-100 dark:border-slate-800 flex items-center justify-between">
                  <div className="truncate flex-1 pr-2">
                    <p className="text-xs font-bold text-slate-800 dark:text-slate-200 truncate">{item.name}</p>
                    <p className="text-[10px] text-slate-400 font-mono">${item.unit_price.toFixed(2)} / {item.unit}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="flex items-center border border-slate-200 dark:border-slate-700 rounded-lg overflow-hidden">
                      <button
                        onClick={() => updateQuantity(item.product_id, -1)}
                        className="px-2 py-1 bg-white dark:bg-slate-800 hover:bg-slate-100 text-xs"
                      >
                        -
                      </button>
                      <span className="px-2.5 py-1 text-xs font-bold font-mono">{item.quantity}</span>
                      <button
                        onClick={() => updateQuantity(item.product_id, 1)}
                        className="px-2 py-1 bg-white dark:bg-slate-800 hover:bg-slate-100 text-xs"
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

        {/* Totals & Payment */}
        <div className="pt-4 border-t border-slate-100 dark:border-slate-800 space-y-4">
          <div className="space-y-1.5 text-xs">
            <div className="flex justify-between text-slate-500">
              <span>Subtotal</span>
              <span className="font-semibold text-slate-800 dark:text-slate-200">${subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-slate-500">
              <span>Tax (8%)</span>
              <span className="font-semibold text-slate-800 dark:text-slate-200">${tax.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-base font-extrabold text-slate-900 dark:text-white pt-2 border-t border-slate-100 dark:border-slate-800">
              <span>Total Payable</span>
              <span>${total.toFixed(2)}</span>
            </div>
          </div>

          <div>
            <label className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider block mb-1.5">
              Payment Method
            </label>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setPaymentMethod('cash')}
                className={`py-2 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                  paymentMethod === 'cash' ? 'bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                <Banknote className="w-3.5 h-3.5" /> Cash
              </button>
              <button
                type="button"
                onClick={() => setPaymentMethod('card')}
                className={`py-2 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                  paymentMethod === 'card' ? 'bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                }`}
              >
                <CreditCard className="w-3.5 h-3.5" /> Card
              </button>
              <button
                type="button"
                onClick={() => setPaymentMethod('upi')}
                className={`py-2 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition ${
                  paymentMethod === 'upi' ? 'bg-brand-600 text-white' : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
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
            className="w-full py-3 text-sm font-bold shadow-lg shadow-brand-500/20"
          >
            Complete FEFO Sale (${total.toFixed(2)})
          </Button>
        </div>
      </div>

      {/* Printable Receipt Modal */}
      {completedSale && (
        <Modal
          isOpen={isReceiptModalOpen}
          onClose={() => setIsReceiptModalOpen(false)}
          title="Sales Checkout Receipt"
          maxWidth="max-w-md"
        >
          <div className="space-y-4 font-mono text-xs">
            <div className="text-center pb-3 border-b border-dashed border-slate-300 dark:border-slate-700">
              <h2 className="text-base font-bold font-sans">StockSense Central Supermarket</h2>
              <p className="text-[10px] text-slate-400">742 Evergreen Terrace, Suite 100</p>
              <p className="text-[11px] font-bold mt-1 text-emerald-600">INVOICE: {completedSale.invoice_number}</p>
              <p className="text-[10px] text-slate-400">{new Date(completedSale.created_at).toLocaleString()}</p>
            </div>

            <div className="divide-y divide-dashed divide-slate-200 dark:divide-slate-800">
              {completedSale.items.map((it) => (
                <div key={it.id} className="py-2 flex justify-between">
                  <div>
                    <span className="font-bold">{it.product_name}</span>
                    <span className="text-[10px] text-slate-400 block">
                      {it.quantity} x ${it.unit_price.toFixed(2)} (FEFO Batches allocated)
                    </span>
                  </div>
                  <span className="font-bold">${it.total_price.toFixed(2)}</span>
                </div>
              ))}
            </div>

            <div className="pt-2 border-t border-dashed border-slate-300 dark:border-slate-700 space-y-1">
              <div className="flex justify-between">
                <span>Subtotal:</span>
                <span>${completedSale.subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span>Tax (8%):</span>
                <span>${completedSale.tax_amount.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-sm font-extrabold pt-1">
                <span>Total Paid ({completedSale.payment_method.toUpperCase()}):</span>
                <span>${completedSale.total_amount.toFixed(2)}</span>
              </div>
            </div>

            <div className="text-center pt-4 text-[10px] text-slate-400">
              Thank you for shopping with us!
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button onClick={() => window.print()} variant="outline" size="sm">
                Print Invoice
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
