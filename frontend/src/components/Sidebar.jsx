import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Package,
  FolderTree,
  Boxes,
  Clock,
  History,
  Users,
  ShoppingCart,
  Receipt,
  Sparkles,
  Bot,
  BarChart3,
  Bell,
  Settings,
  Store,
  ChevronRight,
  LogOut,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Badge } from './common/UIComponents';

export const Sidebar = () => {
  const { user, currentStore, logout } = useAuth();

  const navSections = [
    {
      title: 'CORE COMMERCE',
      items: [
        { name: 'Dashboard', path: '/', icon: LayoutDashboard },
        { name: 'POS & Billing', path: '/pos', icon: ShoppingCart },
        { name: 'Sales Transactions', path: '/sales', icon: Receipt },
      ],
    },
    {
      title: 'INVENTORY & CATALOG',
      items: [
        { name: 'Products Catalog', path: '/products', icon: Package },
        { name: 'Categories', path: '/categories', icon: FolderTree },
        { name: 'Stock Inventory', path: '/inventory', icon: Boxes },
        { name: 'Batches & FEFO Expiry', path: '/batches', icon: Clock },
        { name: 'Stock Ledger History', path: '/movements', icon: History },
      ],
    },
    {
      title: 'PROCUREMENT',
      items: [
        { name: 'Purchase Orders', path: '/purchases', icon: ShoppingCart },
        { name: 'Suppliers', path: '/suppliers', icon: Users },
      ],
    },
    {
      title: 'INTELLIGENCE & AI',
      items: [
        { name: 'AI Demand Forecasts', path: '/ai-insights', icon: Sparkles, badge: 'AI' },
        { name: 'AI Assistant', path: '/ai-assistant', icon: Bot, badge: 'Smart' },
        { name: 'Reports & Analytics', path: '/reports', icon: BarChart3 },
        { name: 'Notifications', path: '/notifications', icon: Bell },
      ],
    },
    {
      title: 'ADMINISTRATION',
      items: [
        { name: 'Users & Roles', path: '/users', icon: Settings },
      ],
    },
  ];

  return (
    <aside className="w-64 bg-white dark:bg-slate-900 border-r border-slate-200 dark:border-slate-800 flex flex-col h-screen shrink-0 select-none">
      {/* Brand Header */}
      <div className="h-16 flex items-center gap-3 px-6 border-b border-slate-100 dark:border-slate-800/80">
        <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-500 flex items-center justify-center text-white shadow-md shadow-brand-500/20 font-black text-lg">
          S
        </div>
        <div>
          <span className="font-extrabold text-lg tracking-tight text-slate-900 dark:text-white flex items-center gap-1.5">
            StockSense
            <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
              AI
            </span>
          </span>
          <p className="text-[11px] text-slate-400 font-medium">Smart Retail Platform</p>
        </div>
      </div>

      {/* Navigation Links */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-6">
        {navSections.map((section, idx) => (
          <div key={idx}>
            <div className="px-3 mb-2 text-[11px] font-bold text-slate-400 dark:text-slate-500 tracking-wider">
              {section.title}
            </div>
            <div className="space-y-1">
              {section.items.map((item) => (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === '/'}
                  className={({ isActive }) =>
                    `flex items-center justify-between px-3 py-2 rounded-lg text-sm font-medium transition-all group ${
                      isActive
                        ? 'bg-brand-50 text-brand-700 dark:bg-brand-950/70 dark:text-brand-300 font-semibold'
                        : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50 dark:text-slate-400 dark:hover:text-slate-200 dark:hover:bg-slate-800/50'
                    }`
                  }
                >
                  <div className="flex items-center gap-3">
                    <item.icon className="w-4 h-4 shrink-0 transition-colors" />
                    <span>{item.name}</span>
                  </div>
                  {item.badge && (
                    <Badge variant="primary" size="sm">
                      {item.badge}
                    </Badge>
                  )}
                </NavLink>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* User Footer */}
      <div className="p-4 border-t border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3 overflow-hidden">
            <div className="w-8 h-8 rounded-full bg-slate-200 dark:bg-slate-700 flex items-center justify-center font-bold text-xs text-slate-700 dark:text-slate-200">
              {user?.full_name?.charAt(0) || 'U'}
            </div>
            <div className="truncate">
              <p className="text-xs font-semibold text-slate-800 dark:text-slate-200 truncate">{user?.full_name}</p>
              <p className="text-[11px] text-slate-400 capitalize">{user?.role} Role</p>
            </div>
          </div>
          <button
            onClick={logout}
            title="Log Out"
            className="p-1.5 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 transition"
          >
            <LogOut className="w-4 h-4" />
          </button>
        </div>
      </div>
    </aside>
  );
};
