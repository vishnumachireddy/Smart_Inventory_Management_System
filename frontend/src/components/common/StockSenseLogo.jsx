import React, { useId } from 'react';
import { Link } from 'react-router-dom';

export const StockSenseMark = ({ className = 'w-8 h-8' }) => {
  const uid = useId().replace(/:/g, '');
  const bgId = `ss-bg-${uid}`;
  const facetId = `ss-facet-${uid}`;

  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 64 64"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={bgId} x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#10B981" />
          <stop offset="55%" stopColor="#0D9488" />
          <stop offset="100%" stopColor="#0F766E" />
        </linearGradient>
        <linearGradient id={facetId} x1="18" y1="14" x2="46" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.98" />
          <stop offset="100%" stopColor="#D1FAE5" stopOpacity="0.9" />
        </linearGradient>
      </defs>
      <rect x="2" y="2" width="60" height="60" rx="16" fill={`url(#${bgId})`} />
      <rect x="3" y="3" width="58" height="58" rx="15" stroke="#FFFFFF" strokeOpacity="0.18" strokeWidth="2" />
      <path
        d="M32 13L49 22.5V41.5L32 51L15 41.5V22.5L32 13Z"
        stroke={`url(#${facetId})`}
        strokeWidth="3.2"
        strokeLinejoin="round"
      />
      <path
        d="M15.8 23L32 32L48.2 23"
        stroke="#FFFFFF"
        strokeOpacity="0.85"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M32 32V50.2"
        stroke="#FFFFFF"
        strokeOpacity="0.85"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
      <path
        d="M23 21.5L29 18L34.5 21L41 17.5"
        stroke="#A7F3D0"
        strokeWidth="2.6"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="41" cy="17.5" r="2.6" fill="#FFFFFF" />
    </svg>
  );
};

export const StockSenseLogo = ({
  to = '/landing',
  name = 'StockSense',
  subtitle = '',
  version = 'v2.4',
  size = 'sm',
  darkText = false,
  onClick,
}) => {
  const markSize = size === 'lg' ? 'w-10 h-10' : 'w-8 h-8';
  const titleClass = darkText
    ? 'font-bold text-base tracking-tight text-white'
    : 'font-semibold text-sm tracking-tight text-slate-900 dark:text-white';
  const subtitleClass = darkText
    ? 'text-[11px] font-mono text-slate-400'
    : 'text-[10px] text-slate-400 dark:text-slate-500 font-mono';

  return (
    <Link
      to={to}
      onClick={onClick}
      aria-label="StockSense Home"
      className="inline-flex items-center gap-2.5 group focus:outline-none"
    >
      <StockSenseMark
        className={`${markSize} shrink-0 drop-shadow-xs transition-transform duration-150 group-hover:scale-105`}
      />
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className={`${titleClass} group-hover:text-emerald-600 dark:group-hover:text-emerald-400 transition-colors`}>
            {name}
          </span>
          {version && (
            <span className="text-[9px] font-mono font-medium text-emerald-600 dark:text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 px-1.5 py-0.2 rounded uppercase">
              {version}
            </span>
          )}
        </div>
        {subtitle && <p className={subtitleClass}>{subtitle}</p>}
      </div>
    </Link>
  );
};
