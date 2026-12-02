import React, { useState, useEffect } from 'react';
import {
  Search,
  Bell,
  Sun,
  Moon,
  Store,
  ChevronDown,
  Menu,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import api from '../services/api';
import { Badge } from './common/UIComponents';
import { useNavigate } from 'react-router-dom';
import { getUserRole } from '../utils/portal';

export const TopNav = ({
  onToggleMobileMenu,
  portalBadge = 'PORTAL',
  portalBadgeVariant = 'info',
  searchPath = null,
  notificationsPath = null,
  profilePath = null,
  allowStoreSwitch = true,
}) => {
  const { user, currentStore, stores, switchStore, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const [notifications, setNotifications] = useState([]);
  const [showNotifMenu, setShowNotifMenu] = useState(false);
  const [showStoreMenu, setShowStoreMenu] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (!notificationsPath) {
      setNotifications([]);
      return undefined;
    }
    const fetchNotifications = async () => {
      if (typeof document !== 'undefined' && document.visibilityState !== 'visible') {
        return;
      }
      try {
        const res = await api.get('/notifications?unread_only=true&limit=5');
        setNotifications(res.data);
      } catch (err) {
        // Silent catch for background poll
      }
    };
    fetchNotifications();
    const timer = setInterval(fetchNotifications, 60000);
    return () => clearInterval(timer);
  }, [notificationsPath]);

  const unreadCount = notifications.length;
  const currentRole = (getUserRole(user) || 'staff').toUpperCase();

  return (
    <header className="h-16 bg-white dark:bg-obsidian-950 border-b border-slate-200/80 dark:border-white/[0.08] px-4 sm:px-6 flex items-center justify-between z-20 shrink-0">
      {/* Left: Mobile Hamburger, Store Context, Optional Search */}
      <div className="flex items-center gap-3 sm:gap-5">
        <button
          onClick={onToggleMobileMenu}
          className="p-1.5 -ml-1 rounded-lg text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-white/[0.06] lg:hidden transition"
          aria-label="Open navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        {/* Store Scope Pill */}
        <div className="relative">
          {currentRole === 'PLATFORM_ADMIN' ? (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-indigo-200/80 dark:border-indigo-500/20 bg-indigo-50/70 dark:bg-indigo-950/30 text-xs font-medium text-indigo-800 dark:text-indigo-200">
              <Store className="w-3.5 h-3.5 text-indigo-600 dark:text-indigo-400" />
              <span className="max-w-[160px] truncate">Global Platform Control</span>
              <span className="text-[10px] font-mono text-indigo-600 dark:text-indigo-400 font-semibold">
                ALL STORES
              </span>
            </div>
          ) : allowStoreSwitch && stores.length > 1 ? (
            <button
              onClick={() => setShowStoreMenu(!showStoreMenu)}
              className="flex items-center gap-2.5 px-3 py-1.5 rounded-lg border border-slate-200/80 dark:border-white/[0.08] bg-slate-50 dark:bg-obsidian-900 hover:bg-slate-100 dark:hover:bg-obsidian-850 transition text-xs font-medium text-slate-800 dark:text-slate-200"
            >
              <Store className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
              <span className="max-w-[160px] truncate">{currentStore?.name || 'Central Supermarket'}</span>
              <span className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 font-semibold">
                {currentStore?.code || 'STR-001'}
              </span>
              <ChevronDown className="w-3 h-3 text-slate-400" />
            </button>
          ) : (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg border border-slate-200/80 dark:border-white/[0.08] bg-slate-50 dark:bg-obsidian-900 text-xs font-medium text-slate-800 dark:text-slate-200">
              <Store className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
              <span className="max-w-[160px] truncate">{currentStore?.name || 'Central Supermarket'}</span>
              <span className="text-[10px] font-mono text-emerald-600 dark:text-emerald-400 font-semibold">
                {currentStore?.code || 'STR-001'}
              </span>
            </div>
          )}

          {showStoreMenu && allowStoreSwitch && stores.length > 1 && (
            <div className="absolute top-full left-0 mt-2 w-64 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card p-2 z-50">
              <div className="px-3 py-1.5 text-[10px] font-mono uppercase tracking-wider text-slate-400 dark:text-slate-500">
                Active Store Scope
              </div>
              <div className="space-y-0.5 mt-1">
                {stores.map((s) => (
                  <button
                    key={s.id}
                    onClick={() => {
                      switchStore(s);
                      setShowStoreMenu(false);
                    }}
                    className={`w-full text-left px-3 py-2 rounded-lg text-xs font-medium flex items-center justify-between transition ${
                      s.id === currentStore?.id
                        ? 'bg-slate-100 text-slate-900 dark:bg-white/[0.08] dark:text-white font-semibold'
                        : 'text-slate-600 dark:text-slate-400 hover:bg-slate-50 dark:hover:bg-obsidian-800 hover:text-slate-900 dark:hover:text-slate-200'
                    }`}
                  >
                    <span className="truncate">{s.name}</span>
                    <span className="text-[10px] text-slate-400 font-mono">{s.code}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Portal-Scoped Search */}
        {searchPath && (
          <div className="relative hidden md:block">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              placeholder="Search products, SKUs, barcodes..."
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  navigate(`${searchPath}?search=${encodeURIComponent(e.target.value)}`);
                }
              }}
              className="pl-9 pr-10 py-1.5 w-60 lg:w-72 rounded-lg text-xs bg-slate-100/70 dark:bg-obsidian-900 border border-transparent focus:border-slate-300 dark:focus:border-white/[0.15] focus:bg-white dark:focus:bg-obsidian-900 focus:outline-none transition-all placeholder:text-slate-400 text-slate-900 dark:text-slate-100"
            />
            <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 px-1.5 py-0.5 text-[9px] font-mono font-medium text-slate-400 dark:text-slate-500 bg-slate-200/60 dark:bg-obsidian-800 rounded border border-slate-300/60 dark:border-white/[0.06] select-none">
              ↵
            </kbd>
          </div>
        )}
      </div>

      {/* Right Controls: Theme, Notifications, Portal Identity & Sign Out */}
      <div className="flex items-center gap-2 sm:gap-3">
        <button
          onClick={toggleTheme}
          title="Toggle Theme"
          className="p-2 text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100 rounded-lg hover:bg-slate-100 dark:hover:bg-obsidian-900 transition"
        >
          {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
        </button>

        {notificationsPath && (
          <div className="relative">
            <button
              onClick={() => setShowNotifMenu(!showNotifMenu)}
              className="p-2 text-slate-500 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100 rounded-lg hover:bg-slate-100 dark:hover:bg-obsidian-900 transition relative"
              title="Inventory Alerts"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute top-2 right-2 w-1.5 h-1.5 rounded-full bg-emerald-500 ring-2 ring-white dark:ring-obsidian-950" />
              )}
            </button>

            {showNotifMenu && (
              <div className="absolute top-full right-0 mt-2 w-80 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card overflow-hidden z-50">
                <div className="p-3 border-b border-slate-100 dark:border-white/[0.06] flex items-center justify-between">
                  <span className="text-xs font-semibold tracking-tight text-slate-900 dark:text-white">
                    Active Alerts ({unreadCount})
                  </span>
                  {unreadCount > 0 && (
                    <button
                      onClick={async () => {
                        try {
                          await api.put('/notifications/read-all');
                          setNotifications([]);
                        } catch (e) {}
                      }}
                      className="text-[10px] font-mono text-slate-500 hover:text-emerald-600 dark:hover:text-emerald-400 transition"
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="divide-y divide-slate-100 dark:divide-white/[0.04] max-h-72 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <div className="p-6 text-center text-xs text-slate-400">All inventory thresholds optimal.</div>
                  ) : (
                    notifications.map((n) => (
                      <div key={n.id} className="p-3 hover:bg-slate-50 dark:hover:bg-white/[0.03] transition">
                        <p className="text-xs font-medium text-slate-900 dark:text-slate-100">{n.title}</p>
                        <p className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5 line-clamp-2">{n.message}</p>
                      </div>
                    ))
                  )}
                </div>
                <div className="p-2 border-t border-slate-100 dark:border-white/[0.06] bg-slate-50 dark:bg-obsidian-950/40 text-center">
                  <button
                    onClick={() => {
                      navigate(notificationsPath);
                      setShowNotifMenu(false);
                    }}
                    className="text-xs font-medium text-emerald-600 dark:text-emerald-400 hover:underline"
                  >
                    View all alerts →
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Authenticated Portal Identity Badge (Static — NO role switching) */}
        <div className="pl-2.5 border-l border-slate-200/80 dark:border-white/[0.08] flex items-center gap-2">
          <button
            type="button"
            onClick={() => profilePath && navigate(profilePath)}
            className="flex items-center gap-2 px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] hover:border-slate-300 dark:hover:border-white/[0.15] transition text-xs"
            title={profilePath ? 'View Profile' : `${user?.full_name || ''} (${currentRole})`}
          >
            <Badge variant={portalBadgeVariant} size="sm">
              {portalBadge}
            </Badge>
            <span className="hidden sm:inline text-xs font-medium text-slate-700 dark:text-slate-200 max-w-[130px] truncate">
              {user?.full_name}
            </span>
          </button>

          <button
            onClick={logout}
            title="Sign Out"
            className="p-2 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 rounded-lg hover:bg-slate-100 dark:hover:bg-obsidian-900 transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </header>
  );
};
