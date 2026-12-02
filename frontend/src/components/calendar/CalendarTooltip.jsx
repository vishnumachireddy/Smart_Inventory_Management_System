import React from 'react';
import {
  Calendar as CalendarIcon,
  Package,
  ArrowUpRight,
  ArrowDownRight,
  AlertOctagon,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  Info,
  DollarSign,
} from 'lucide-react';

export const CalendarTooltip = ({ day, position }) => {
  if (!day || !position) return null;

  const {
    date,
    day_of_week,
    opening_stock,
    received,
    sold,
    expired,
    adjustments,
    closing_stock,
    stock_value,
    status,
    status_reasons,
    reconciliation_valid,
  } = day;

  // Format date nicely: e.g. "Thursday, Nov 26, 2026"
  const formattedDate = new Date(`${date}T00:00:00`).toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

  const statusConfigs = {
    healthy: {
      badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/70 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/80',
      icon: CheckCircle2,
      label: 'Healthy Stock Buffer',
    },
    warning: {
      badge: 'bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300 border-amber-200 dark:border-amber-800/80',
      icon: AlertTriangle,
      label: 'Warning / Low Stock Risk',
    },
    critical: {
      badge: 'bg-rose-100 text-rose-800 dark:bg-rose-950/70 dark:text-rose-300 border-rose-200 dark:border-rose-800/80',
      icon: AlertOctagon,
      label: 'Critical / Expiry or Stockout',
    },
    no_activity: {
      badge: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-200 dark:border-slate-700',
      icon: Info,
      label: 'No Activity Recorded',
    },
  };

  const currentStatus = statusConfigs[status] || statusConfigs.no_activity;
  const StatusIcon = currentStatus.icon;

  // Ensure tooltip doesn't overflow screen horizontally
  const leftPos = Math.min(Math.max(position.x - 170, 16), window.innerWidth - 360);
  const topPos = position.y - 12; // place above or alongside

  return (
    <div
      style={{
        position: 'fixed',
        left: `${leftPos}px`,
        bottom: `${window.innerHeight - topPos}px`,
        zIndex: 50,
      }}
      className="w-84 pointer-events-none transition-all duration-150 animate-in fade-in zoom-in-95"
    >
      <div className="bg-white/95 dark:bg-slate-900/95 backdrop-blur-md rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 p-4 text-slate-800 dark:text-slate-100 space-y-3 ring-1 ring-black/5">
        {/* Header: Date + Status */}
        <div className="flex items-start justify-between gap-2 border-b border-slate-100 dark:border-slate-800 pb-2.5">
          <div>
            <div className="flex items-center gap-1.5 text-xs font-bold text-slate-400 dark:text-slate-500 uppercase tracking-wider">
              <CalendarIcon className="w-3.5 h-3.5" />
              <span>{day_of_week}</span>
            </div>
            <h4 className="text-sm font-extrabold text-slate-900 dark:text-white mt-0.5">
              {formattedDate}
            </h4>
          </div>

          <span
            className={`inline-flex items-center gap-1 text-[11px] font-bold px-2 py-0.5 rounded-full border ${currentStatus.badge}`}
          >
            <StatusIcon className="w-3 h-3" />
            {currentStatus.label.split('/')[0].trim()}
          </span>
        </div>

        {/* Quick Metrics Grid */}
        <div className="grid grid-cols-2 gap-2 text-xs">
          <div className="bg-slate-50 dark:bg-slate-800/50 p-2 rounded-xl border border-slate-100 dark:border-slate-800">
            <div className="text-[11px] text-slate-400 font-medium">Closing Stock</div>
            <div className="text-base font-extrabold text-slate-900 dark:text-white flex items-baseline gap-1 mt-0.5">
              {closing_stock.toLocaleString()}
              <span className="text-[10px] font-normal text-slate-400">units</span>
            </div>
          </div>

          <div className="bg-slate-50 dark:bg-slate-800/50 p-2 rounded-xl border border-slate-100 dark:border-slate-800">
            <div className="text-[11px] text-slate-400 font-medium">Est. Valuation</div>
            <div className="text-base font-extrabold text-brand-600 dark:text-brand-400 flex items-baseline gap-0.5 mt-0.5">
              ${(stock_value || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </div>
          </div>
        </div>

        {/* Daily Stock Reconciliation Breakdown */}
        <div className="bg-slate-50/70 dark:bg-slate-800/30 rounded-xl p-2.5 border border-slate-100 dark:border-slate-800 space-y-1.5">
          <div className="flex items-center justify-between text-[11px] font-bold text-slate-500 dark:text-slate-400 uppercase tracking-wider pb-1 border-b border-slate-200/60 dark:border-slate-700/60">
            <span>Daily Reconciliation</span>
            {reconciliation_valid ? (
              <span className="text-emerald-600 dark:text-emerald-400 font-bold flex items-center gap-0.5 normal-case text-[10px]">
                <CheckCircle2 className="w-3 h-3" /> Verified
              </span>
            ) : (
              <span className="text-amber-500 font-bold normal-case text-[10px]">
                Incomplete Ledger
              </span>
            )}
          </div>

          <div className="space-y-1 text-xs">
            <div className="flex items-center justify-between text-slate-600 dark:text-slate-300">
              <span className="font-medium">Opening Stock</span>
              <span className="font-semibold">{opening_stock.toLocaleString()}</span>
            </div>

            <div className="flex items-center justify-between text-emerald-600 dark:text-emerald-400">
              <span className="flex items-center gap-1">
                <ArrowUpRight className="w-3 h-3" />
                <span>(+) Stock Received</span>
              </span>
              <span className="font-semibold">+{received.toLocaleString()}</span>
            </div>

            <div className="flex items-center justify-between text-indigo-600 dark:text-indigo-400">
              <span className="flex items-center gap-1">
                <ArrowDownRight className="w-3 h-3" />
                <span>(-) Units Sold</span>
              </span>
              <span className="font-semibold">-{sold.toLocaleString()}</span>
            </div>

            <div className="flex items-center justify-between text-rose-600 dark:text-rose-400">
              <span className="flex items-center gap-1">
                <AlertOctagon className="w-3 h-3" />
                <span>(-) Expired / Written Off</span>
              </span>
              <span className="font-semibold">-{expired.toLocaleString()}</span>
            </div>

            <div className="flex items-center justify-between text-amber-600 dark:text-amber-400">
              <span className="flex items-center gap-1">
                <RefreshCw className="w-3 h-3" />
                <span>(+/-) Other Adjustments</span>
              </span>
              <span className="font-semibold">
                {adjustments >= 0 ? `+${adjustments}` : adjustments}
              </span>
            </div>

            <div className="pt-1.5 border-t border-slate-200 dark:border-slate-700 flex items-center justify-between font-bold text-slate-900 dark:text-white">
              <span>(=) Closing Stock</span>
              <span className="text-brand-600 dark:text-brand-400 font-extrabold">
                {closing_stock.toLocaleString()} units
              </span>
            </div>
          </div>
        </div>

        {/* Status Reasons / Insight note */}
        {status_reasons && status_reasons.length > 0 && (
          <div className="text-[11px] text-slate-500 dark:text-slate-400 flex items-start gap-1.5 bg-white dark:bg-slate-900 p-2 rounded-lg border border-slate-100 dark:border-slate-800">
            <Info className="w-3.5 h-3.5 text-brand-500 shrink-0 mt-0.5" />
            <span>{status_reasons[0]}</span>
          </div>
        )}

        {/* Footer Hint */}
        <div className="text-[10px] text-slate-400 text-center font-medium">
          Click date cell to open full audit ledger & invoice breakdown
        </div>
      </div>
    </div>
  );
};
