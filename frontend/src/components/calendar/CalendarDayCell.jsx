import React from 'react';
import { ArrowDownRight, ArrowUpRight, AlertOctagon, RefreshCw, CheckCircle2, AlertTriangle } from 'lucide-react';

export const CalendarDayCell = ({
  day,
  isSelected,
  onClick,
  onMouseEnter,
  onMouseLeave,
}) => {
  const {
    date,
    day_number,
    is_today,
    opening_stock,
    received,
    sold,
    expired,
    adjustments,
    closing_stock,
    status,
    activity_count,
  } = day;

  // Visual status configurations
  const statusStyles = {
    healthy: {
      border: 'border-slate-200 dark:border-slate-800 hover:border-emerald-500/50',
      bg: 'bg-white dark:bg-slate-900',
      badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800/60',
      dot: 'bg-emerald-500',
      label: 'Healthy',
    },
    warning: {
      border: 'border-amber-200 dark:border-amber-900/60 hover:border-amber-500/60',
      bg: 'bg-amber-50/20 dark:bg-amber-950/10',
      badge: 'bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 border-amber-200 dark:border-amber-800/60',
      dot: 'bg-amber-500',
      label: 'Warning',
    },
    critical: {
      border: 'border-rose-200 dark:border-rose-900/60 hover:border-rose-500/60',
      bg: 'bg-rose-50/20 dark:bg-rose-950/10',
      badge: 'bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300 border-rose-200 dark:border-rose-800/60',
      dot: 'bg-rose-500',
      label: 'Critical',
    },
    no_activity: {
      border: 'border-slate-200/70 dark:border-slate-800/60 hover:border-slate-400 dark:hover:border-slate-700',
      bg: 'bg-slate-50/50 dark:bg-slate-900/40',
      badge: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400 border-slate-200 dark:border-slate-700',
      dot: 'bg-slate-300 dark:bg-slate-600',
      label: 'Idle',
    },
  };

  const style = statusStyles[status] || statusStyles.no_activity;

  return (
    <div
      onClick={() => onClick(day)}
      onMouseEnter={(e) => onMouseEnter(e, day)}
      onMouseLeave={onMouseLeave}
      className={`relative min-h-[110px] p-2.5 rounded-xl border transition-all duration-150 flex flex-col justify-between cursor-pointer group ${
        style.bg
      } ${style.border} ${
        isSelected
          ? 'ring-2 ring-brand-500 ring-offset-2 dark:ring-offset-slate-950 shadow-md'
          : 'hover:shadow-sm'
      }`}
    >
      {/* Top Bar: Date Number + Indicators */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-1.5">
          <span
            className={`w-7 h-7 flex items-center justify-center rounded-lg text-xs font-bold transition-colors ${
              is_today
                ? 'bg-brand-600 text-white shadow-sm font-extrabold'
                : 'text-slate-700 dark:text-slate-300 group-hover:text-brand-600 dark:group-hover:text-brand-400'
            }`}
          >
            {day_number}
          </span>
          {is_today && (
            <span className="text-[10px] uppercase font-bold tracking-wider text-brand-600 dark:text-brand-400 bg-brand-50 dark:bg-brand-950/60 px-1 py-0.5 rounded">
              Today
            </span>
          )}
        </div>

        {/* Health Status Indicator */}
        <div className="flex items-center gap-1">
          <span className={`w-2 h-2 rounded-full ${style.dot}`} />
          {status === 'critical' && (
            <AlertOctagon className="w-3.5 h-3.5 text-rose-500" />
          )}
          {status === 'warning' && (
            <AlertTriangle className="w-3.5 h-3.5 text-amber-500" />
          )}
        </div>
      </div>

      {/* Middle: Activity Badges */}
      <div className="my-1.5 space-y-1">
        {activity_count > 0 ? (
          <div className="flex flex-wrap gap-1">
            {received > 0 && (
              <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-emerald-700 dark:text-emerald-300 bg-emerald-50 dark:bg-emerald-950/60 px-1.5 py-0.5 rounded border border-emerald-200 dark:border-emerald-800/40">
                <ArrowUpRight className="w-2.5 h-2.5" />
                +{received}
              </span>
            )}
            {sold > 0 && (
              <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-indigo-700 dark:text-indigo-300 bg-indigo-50 dark:bg-indigo-950/60 px-1.5 py-0.5 rounded border border-indigo-200 dark:border-indigo-800/40">
                <ArrowDownRight className="w-2.5 h-2.5" />
                -{sold}
              </span>
            )}
            {expired > 0 && (
              <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-rose-700 dark:text-rose-300 bg-rose-50 dark:bg-rose-950/60 px-1.5 py-0.5 rounded border border-rose-200 dark:border-rose-800/40">
                <AlertOctagon className="w-2.5 h-2.5" />
                -{expired}
              </span>
            )}
            {adjustments !== 0 && (
              <span className="inline-flex items-center gap-0.5 text-[10px] font-semibold text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/60 px-1.5 py-0.5 rounded border border-amber-200 dark:border-amber-800/40">
                <RefreshCw className="w-2.5 h-2.5" />
                {adjustments > 0 ? `+${adjustments}` : adjustments}
              </span>
            )}
          </div>
        ) : (
          <div className="text-[11px] text-slate-400 dark:text-slate-600 font-medium italic">
            No activity
          </div>
        )}
      </div>

      {/* Bottom Bar: Closing Inventory */}
      <div className="pt-1.5 border-t border-slate-100 dark:border-slate-800/60 flex items-center justify-between text-[11px]">
        <span className="text-slate-400 dark:text-slate-500 font-medium">Stock:</span>
        <span className="font-bold text-slate-900 dark:text-slate-100">
          {closing_stock.toLocaleString()}{' '}
          <span className="text-[10px] font-normal text-slate-400">units</span>
        </span>
      </div>
    </div>
  );
};
