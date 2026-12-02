import React from 'react';

export const Badge = ({ children, variant = 'default', size = 'md', className = '' }) => {
  const variants = {
    default: 'bg-slate-100 text-slate-700 dark:bg-obsidian-800 dark:text-slate-300 border border-slate-200/80 dark:border-white/[0.08]',
    primary: 'bg-emerald-500/10 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400 border border-emerald-500/25',
    success: 'bg-emerald-500/10 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400 border border-emerald-500/25',
    warning: 'bg-amber-500/10 text-amber-700 dark:bg-amber-500/15 dark:text-amber-400 border border-amber-500/25',
    danger: 'bg-rose-500/10 text-rose-700 dark:bg-rose-500/15 dark:text-rose-400 border border-rose-500/25',
    info: 'bg-blue-500/10 text-blue-700 dark:bg-blue-500/15 dark:text-blue-400 border border-blue-500/25',
    purple: 'bg-purple-500/10 text-purple-700 dark:bg-purple-500/15 dark:text-purple-400 border border-purple-500/25',
    cyan: 'bg-cyan-500/10 text-cyan-700 dark:bg-cyan-500/15 dark:text-cyan-400 border border-cyan-500/25',
    neutral: 'bg-slate-100 text-slate-600 dark:bg-obsidian-850 dark:text-slate-400 border border-slate-200/60 dark:border-white/[0.06]',
  };

  const sizes = {
    sm: 'text-[10px] px-2 py-0.5 font-mono uppercase tracking-wider rounded-md',
    md: 'text-xs px-2.5 py-0.5 font-medium rounded-md',
    lg: 'text-xs px-3 py-1 font-semibold rounded-lg',
  };

  return (
    <span className={`inline-flex items-center gap-1.5 font-medium ${variants[variant] || variants.default} ${sizes[size]} ${className}`}>
      {children}
    </span>
  );
};

export const Card = ({ children, className = '', title, subtitle, headerAction }) => {
  return (
    <div className={`bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden ${className}`}>
      {(title || subtitle || headerAction) && (
        <div className="px-5 py-3.5 border-b border-slate-100 dark:border-white/[0.06] flex items-center justify-between">
          <div>
            {title && <h3 className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">{title}</h3>}
            {subtitle && <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 font-normal">{subtitle}</p>}
          </div>
          {headerAction && <div>{headerAction}</div>}
        </div>
      )}
      <div className="p-5">{children}</div>
    </div>
  );
};

export const Button = ({
  children,
  type = 'button',
  variant = 'primary',
  size = 'md',
  disabled = false,
  loading = false,
  onClick,
  className = '',
  icon: Icon,
}) => {
  const variants = {
    primary: 'bg-emerald-600 hover:bg-emerald-500 text-white shadow-sm ring-1 ring-emerald-500/40 active:scale-[0.99] border border-transparent font-medium',
    dark: 'bg-slate-900 hover:bg-black text-white dark:bg-white dark:hover:bg-slate-100 dark:text-obsidian-950 shadow-subtle active:scale-[0.99] border border-transparent font-medium',
    accent: 'bg-blue-600 hover:bg-blue-500 text-white shadow-sm ring-1 ring-blue-500/30 active:scale-[0.99] font-medium',
    secondary: 'bg-slate-100 hover:bg-slate-200 text-slate-800 dark:bg-obsidian-800 dark:hover:bg-obsidian-750 dark:text-slate-200 border border-slate-200/80 dark:border-white/[0.08]',
    outline: 'border border-slate-200 dark:border-white/[0.1] hover:bg-slate-50 dark:hover:bg-obsidian-800 text-slate-700 dark:text-slate-200',
    danger: 'bg-rose-600 hover:bg-rose-700 text-white shadow-subtle border border-transparent',
    ghost: 'hover:bg-slate-100 dark:hover:bg-obsidian-800 text-slate-600 dark:text-slate-400',
  };

  const sizes = {
    sm: 'text-xs px-2.5 py-1.5 rounded-lg',
    md: 'text-xs px-3.5 py-2 rounded-lg font-medium',
    lg: 'text-sm px-4 py-2.5 rounded-xl font-semibold',
  };

  return (
    <button
      type={type}
      disabled={disabled || loading}
      onClick={onClick}
      className={`inline-flex items-center justify-center gap-2 transition duration-150 disabled:opacity-50 disabled:cursor-not-allowed select-none ${variants[variant] || variants.primary} ${sizes[size]} ${className}`}
    >
      {loading ? (
        <svg className="animate-spin h-3.5 w-3.5 text-current" fill="none" viewBox="0 0 24 24">
          <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
          <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
        </svg>
      ) : Icon ? (
        <Icon className="w-3.5 h-3.5 shrink-0" />
      ) : null}
      {children}
    </button>
  );
};
