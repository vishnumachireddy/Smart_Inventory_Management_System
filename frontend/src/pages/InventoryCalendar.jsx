import React, { useState, useEffect, useMemo } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Calendar as CalendarIcon,
  Filter,
  RefreshCw,
  ArrowUpRight,
  ArrowDownRight,
  AlertOctagon,
  Boxes,
  CheckCircle2,
  AlertTriangle,
  Info,
  Layers,
  Sparkles,
} from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { CalendarDayCell } from '../components/calendar/CalendarDayCell';
import { CalendarTooltip } from '../components/calendar/CalendarTooltip';
import { ActivityDrawer } from '../components/calendar/ActivityDrawer';

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December'
];

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export const InventoryCalendar = () => {
  const { currentStore } = useAuth();
  const today = new Date();

  // Calendar State
  const [currentYear, setCurrentYear] = useState(today.getFullYear());
  const [currentMonth, setCurrentMonth] = useState(today.getMonth() + 1); // 1-12

  // Filters State
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedProduct, setSelectedProduct] = useState('');
  const [activityType, setActivityType] = useState('');

  // Dropdown options
  const [categories, setCategories] = useState([]);
  const [products, setProducts] = useState([]);

  // Data & Loading
  const [loading, setLoading] = useState(false);
  const [calendarData, setCalendarData] = useState(null);
  const [error, setError] = useState(null);

  // Hover Tooltip State
  const [hoveredDay, setHoveredDay] = useState(null);
  const [tooltipPos, setTooltipPos] = useState(null);

  // Drawer Detail State
  const [selectedDate, setSelectedDate] = useState(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  // 1. Fetch Categories & Products for Filter Dropdowns
  useEffect(() => {
    const fetchFilterOptions = async () => {
      try {
        const [catRes, prodRes] = await Promise.all([
          api.get('/categories'),
          api.get('/products?page_size=100'),
        ]);
        setCategories(catRes.data || []);
        setProducts(prodRes.data?.items || []);
      } catch (err) {
        console.error('Failed to load filter options:', err);
      }
    };
    fetchFilterOptions();
  }, [currentStore]);

  // 2. Fetch Monthly Activity Data from Backend
  const fetchMonthlyActivity = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {
        year: currentYear,
        month: currentMonth,
      };
      if (selectedCategory) params.category_id = selectedCategory;
      if (selectedProduct) params.product_id = selectedProduct;
      if (activityType) params.activity_type = activityType;

      const res = await api.get('/inventory/activity-calendar', { params });
      setCalendarData(res.data);
    } catch (err) {
      console.error('Failed to fetch calendar data:', err);
      setError(err.response?.data?.detail || 'Unable to load inventory activity calendar.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMonthlyActivity();
  }, [currentYear, currentMonth, selectedCategory, selectedProduct, activityType, currentStore]);

  // Navigation handlers
  const handlePrevMonth = () => {
    if (currentMonth === 1) {
      setCurrentMonth(12);
      setCurrentYear((prev) => prev - 1);
    } else {
      setCurrentMonth((prev) => prev - 1);
    }
  };

  const handleNextMonth = () => {
    if (currentMonth === 12) {
      setCurrentMonth(1);
      setCurrentYear((prev) => prev + 1);
    } else {
      setCurrentMonth((prev) => prev + 1);
    }
  };

  const handleToday = () => {
    const now = new Date();
    setCurrentYear(now.getFullYear());
    setCurrentMonth(now.getMonth() + 1);
    setSelectedDate(now.toISOString().split('T')[0]);
    setIsDrawerOpen(true);
  };

  // Tooltip Handlers
  const handleCellMouseEnter = (e, day) => {
    const rect = e.currentTarget.getBoundingClientRect();
    setTooltipPos({
      x: rect.left + rect.width / 2,
      y: rect.top,
    });
    setHoveredDay(day);
  };

  const handleCellMouseLeave = () => {
    setHoveredDay(null);
    setTooltipPos(null);
  };

  // Drawer Click Handler
  const handleCellClick = (day) => {
    setSelectedDate(day.date);
    setIsDrawerOpen(true);
  };

  // Grid alignment calculations
  const { prefixPaddingDays, suffixPaddingDays } = useMemo(() => {
    const firstDayIndex = new Date(currentYear, currentMonth - 1, 1).getDay(); // 0 = Sun
    const totalDaysInMonth = new Date(currentYear, currentMonth, 0).getDate();
    const lastDayIndex = new Date(currentYear, currentMonth - 1, totalDaysInMonth).getDay();

    const prefix = Array.from({ length: firstDayIndex });
    const suffixCount = 6 - lastDayIndex;
    const suffix = Array.from({ length: suffixCount });

    return { prefixPaddingDays: prefix, suffixPaddingDays: suffix };
  }, [currentYear, currentMonth]);

  // Filtered products list based on selected category
  const filteredProducts = useMemo(() => {
    if (!selectedCategory) return products;
    return products.filter((p) => p.category_id === parseInt(selectedCategory));
  }, [products, selectedCategory]);

  return (
    <div className="space-y-6 pb-12">
      {/* Page Header */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-black tracking-tight text-slate-900 dark:text-white flex items-center gap-2.5">
              <CalendarIcon className="w-7 h-7 text-brand-600 dark:text-brand-400" />
              Inventory Activity Calendar
            </h1>
            <span className="text-xs uppercase font-extrabold tracking-wider px-2 py-0.5 rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300 border border-brand-200 dark:border-brand-800">
              Historical Ledger
            </span>
          </div>
          <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
            Reconstruct daily stock reconciliation, sales outflow, goods received, and FEFO expiry tracking.
          </p>
        </div>

        {/* Quick Month Control Header */}
        <div className="flex items-center gap-2">
          <button
            onClick={handleToday}
            className="px-3.5 py-2 text-xs font-bold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 rounded-xl transition-all shadow-sm"
          >
            Today
          </button>

          <div className="flex items-center bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl p-1 shadow-sm">
            <button
              onClick={handlePrevMonth}
              className="p-1.5 text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors"
              title="Previous Month"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-1.5 px-3">
              <select
                value={currentMonth}
                onChange={(e) => setCurrentMonth(parseInt(e.target.value))}
                className="bg-transparent text-sm font-bold text-slate-900 dark:text-white border-none focus:outline-none cursor-pointer py-1"
              >
                {MONTH_NAMES.map((name, idx) => (
                  <option key={idx} value={idx + 1} className="dark:bg-slate-800">
                    {name}
                  </option>
                ))}
              </select>

              <select
                value={currentYear}
                onChange={(e) => setCurrentYear(parseInt(e.target.value))}
                className="bg-transparent text-sm font-bold text-slate-900 dark:text-white border-none focus:outline-none cursor-pointer py-1"
              >
                {[2024, 2025, 2026, 2027].map((yr) => (
                  <option key={yr} value={yr} className="dark:bg-slate-800">
                    {yr}
                  </option>
                ))}
              </select>
            </div>

            <button
              onClick={handleNextMonth}
              className="p-1.5 text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-700 rounded-lg transition-colors"
              title="Next Month"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          <button
            onClick={fetchMonthlyActivity}
            disabled={loading}
            className="p-2 text-slate-500 hover:text-slate-800 dark:hover:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl transition-all shadow-sm"
            title="Refresh Ledger"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin text-brand-600' : ''}`} />
          </button>
        </div>
      </div>

      {/* Monthly KPI Metrics Strip */}
      {calendarData && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <Boxes className="w-3.5 h-3.5 text-slate-400" />
              Opening Stock
            </div>
            <div className="text-xl font-black text-slate-900 dark:text-white mt-1">
              {calendarData.total_opening_stock.toLocaleString()}{' '}
              <span className="text-xs font-normal text-slate-400">units</span>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-emerald-50/40 dark:bg-emerald-950/20 border border-emerald-100 dark:border-emerald-900/40 shadow-sm">
            <div className="text-[11px] font-bold text-emerald-700 dark:text-emerald-300 uppercase tracking-wider flex items-center gap-1.5">
              <ArrowUpRight className="w-3.5 h-3.5" />
              Total Inbound
            </div>
            <div className="text-xl font-black text-emerald-700 dark:text-emerald-300 mt-1">
              +{calendarData.total_received.toLocaleString()}{' '}
              <span className="text-xs font-normal text-emerald-600">units</span>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-indigo-50/40 dark:bg-indigo-950/20 border border-indigo-100 dark:border-indigo-900/40 shadow-sm">
            <div className="text-[11px] font-bold text-indigo-700 dark:text-indigo-300 uppercase tracking-wider flex items-center gap-1.5">
              <ArrowDownRight className="w-3.5 h-3.5" />
              Total Sold
            </div>
            <div className="text-xl font-black text-indigo-700 dark:text-indigo-300 mt-1">
              -{calendarData.total_sold.toLocaleString()}{' '}
              <span className="text-xs font-normal text-indigo-600">units</span>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-rose-50/40 dark:bg-rose-950/20 border border-rose-100 dark:border-rose-900/40 shadow-sm">
            <div className="text-[11px] font-bold text-rose-700 dark:text-rose-300 uppercase tracking-wider flex items-center gap-1.5">
              <AlertOctagon className="w-3.5 h-3.5" />
              Expired / Waste
            </div>
            <div className="text-xl font-black text-rose-700 dark:text-rose-300 mt-1">
              -{calendarData.total_expired.toLocaleString()}{' '}
              <span className="text-xs font-normal text-rose-600">units</span>
            </div>
          </div>

          <div className="p-4 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm">
            <div className="text-[11px] font-bold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <Layers className="w-3.5 h-3.5 text-brand-500" />
              Month-End Stock
            </div>
            <div className="text-xl font-black text-brand-600 dark:text-brand-400 mt-1">
              {calendarData.total_closing_stock.toLocaleString()}{' '}
              <span className="text-xs font-normal text-slate-400">units</span>
            </div>
          </div>
        </div>
      )}

      {/* Filter Bar */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-4 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 text-xs font-bold text-slate-400 uppercase tracking-wider">
            <Filter className="w-3.5 h-3.5" />
            <span>Filters:</span>
          </div>

          {/* Category Filter */}
          <select
            value={selectedCategory}
            onChange={(e) => {
              setSelectedCategory(e.target.value);
              setSelectedProduct('');
            }}
            className="text-xs font-semibold px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>

          {/* Product Filter */}
          <select
            value={selectedProduct}
            onChange={(e) => setSelectedProduct(e.target.value)}
            className="text-xs font-semibold px-3 py-2 rounded-xl bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 focus:outline-none focus:ring-2 focus:ring-brand-500/20 max-w-xs"
          >
            <option value="">All Products</option>
            {filteredProducts.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.sku})
              </option>
            ))}
          </select>

          {(selectedCategory || selectedProduct || activityType) && (
            <button
              onClick={() => {
                setSelectedCategory('');
                setSelectedProduct('');
                setActivityType('');
              }}
              className="text-xs text-brand-600 hover:text-brand-700 font-bold px-2 py-1 rounded hover:bg-brand-50 dark:hover:bg-brand-950/40 transition-colors"
            >
              Reset Filters
            </button>
          )}
        </div>

        {/* Activity Type Quick Pills */}
        <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800/80 p-1 rounded-xl text-xs font-semibold self-start md:self-auto overflow-x-auto">
          {[
            { id: '', label: 'All Activities' },
            { id: 'sales', label: 'Sales Outflow' },
            { id: 'receiving', label: 'Inbound Inflow' },
            { id: 'expired', label: 'Expiries' },
            { id: 'adjustments', label: 'Adjustments' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActivityType(tab.id)}
              className={`px-3 py-1.5 rounded-lg transition-all whitespace-nowrap ${
                activityType === tab.id
                  ? 'bg-white dark:bg-slate-900 text-slate-900 dark:text-white shadow-xs font-bold'
                  : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Main Calendar Card */}
      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-6 shadow-sm">
        {/* Calendar Month Header */}
        <div className="flex items-center justify-between pb-4 border-b border-slate-100 dark:border-slate-800">
          <div>
            <h2 className="text-xl font-extrabold text-slate-900 dark:text-white">
              {MONTH_NAMES[currentMonth - 1]} {currentYear}
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Hover over any day to preview daily reconciliation • Click cell to inspect invoice breakdown
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-xs font-bold text-slate-600 dark:text-slate-300">
              Live Ledger Synced
            </span>
          </div>
        </div>

        {/* Weekday Names Header */}
        <div className="grid grid-cols-7 gap-2 my-3 text-center text-xs font-bold uppercase tracking-wider text-slate-400 dark:text-slate-500">
          {WEEKDAYS.map((wd) => (
            <div key={wd} className="py-1">
              {wd}
            </div>
          ))}
        </div>

        {/* Calendar Day Grid */}
        <div className="grid grid-cols-7 gap-2.5">
          {/* Prefix padding for days from previous month */}
          {prefixPaddingDays.map((_, idx) => (
            <div
              key={`prefix-${idx}`}
              className="min-h-[110px] rounded-xl border border-dashed border-slate-100 dark:border-slate-800/40 bg-slate-50/30 dark:bg-slate-900/20 opacity-40 select-none"
            />
          ))}

          {/* Active Days of Month */}
          {calendarData?.days.map((day) => (
            <CalendarDayCell
              key={day.date}
              day={day}
              isSelected={selectedDate === day.date}
              onClick={handleCellClick}
              onMouseEnter={handleCellMouseEnter}
              onMouseLeave={handleCellMouseLeave}
            />
          ))}

          {/* Suffix padding for days to complete the week */}
          {suffixPaddingDays.map((_, idx) => (
            <div
              key={`suffix-${idx}`}
              className="min-h-[110px] rounded-xl border border-dashed border-slate-100 dark:border-slate-800/40 bg-slate-50/30 dark:bg-slate-900/20 opacity-40 select-none"
            />
          ))}
        </div>

        {/* Legend */}
        <div className="mt-6 pt-5 border-t border-slate-100 dark:border-slate-800 flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex flex-wrap items-center gap-5">
            <span className="font-bold text-slate-400 uppercase tracking-wider">
              Health Status:
            </span>

            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500" />
              <span className="font-semibold text-slate-700 dark:text-slate-300">Healthy</span>
              <span className="text-slate-400">(Safe operating buffer)</span>
            </div>

            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-amber-500" />
              <span className="font-semibold text-slate-700 dark:text-slate-300">Warning</span>
              <span className="text-slate-400">(Approaching reorder point)</span>
            </div>

            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
              <span className="font-semibold text-slate-700 dark:text-slate-300">Critical</span>
              <span className="text-slate-400">(Stockout or expiry loss)</span>
            </div>

            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-full bg-slate-300 dark:bg-slate-600" />
              <span className="font-semibold text-slate-700 dark:text-slate-300">No Activity</span>
              <span className="text-slate-400">(No recorded movement)</span>
            </div>
          </div>

          <div className="text-slate-400 font-medium">
            Formula: <code className="font-mono text-brand-600 dark:text-brand-400 font-semibold">Closing = Opening + Rec - Sold - Exp + Adj</code>
          </div>
        </div>
      </div>

      {/* Floating Hover Tooltip */}
      <CalendarTooltip day={hoveredDay} position={tooltipPos} />

      {/* Slide-over Activity Detail Drawer */}
      <ActivityDrawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        targetDate={selectedDate}
        categoryId={selectedCategory}
        productId={selectedProduct}
      />
    </div>
  );
};
