import React from 'react';
import { NavLink } from 'react-router-dom';
import { LogOut, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getUserRole } from '../utils/portal';
import { StockSenseLogo } from './common/StockSenseLogo';

export const Sidebar = ({
  isOpen,
  onClose,
  navSections = [],
  portalName = 'StockSense',
  portalSubtitle = 'Retail Intelligence',
  accentGradient = 'bg-gradient-to-br from-emerald-500 to-teal-700',
  activeClass = 'bg-emerald-500/10 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400 font-semibold border-l-2 border-emerald-500 pl-2',
}) => {
  const { user, logout } = useAuth();
  const userRole = (getUserRole(user) || 'staff').toUpperCase();

  return (
    <>
      {isOpen && (
        <div
          onClick={onClose}
          className="fixed inset-0 bg-slate-950/70 backdrop-blur-xs z-40 lg:hidden transition-opacity"
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed lg:static inset-y-0 left-0 z-50 w-64 bg-white dark:bg-obsidian-900 border-r border-slate-200/80 dark:border-white/[0.08] flex flex-col h-screen shrink-0 select-none shadow-xl lg:shadow-none transition-transform duration-300 ease-in-out ${
          isOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        }`}
      >
        {/* Brand Header */}
        <div className="h-16 flex items-center justify-between px-5 border-b border-slate-100 dark:border-white/[0.06]">
          <StockSenseLogo
            to="/landing"
            name={portalName}
            subtitle={portalSubtitle}
            onClick={() => {
              if (window.innerWidth < 1024) {
                onClose?.();
              }
            }}
          />

          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-white/[0.06] lg:hidden transition"
            aria-label="Close navigation menu"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Navigation Links */}
        <div className="flex-1 overflow-y-auto px-3.5 py-4 space-y-5">
          {navSections.map((section, idx) => (
            <div key={idx}>
              <div className="px-2.5 mb-1.5 text-[10px] font-mono font-medium uppercase tracking-wider text-slate-400 dark:text-slate-500">
                {section.title}
              </div>
              <div className="space-y-0.5">
                {section.items.map((item) => (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    end={Boolean(item.end)}
                    onClick={() => {
                      if (window.innerWidth < 1024) {
                        onClose?.();
                      }
                    }}
                    className={({ isActive }) =>
                      `flex items-center justify-between px-2.5 py-1.5 rounded-lg text-xs transition duration-150 group ${
                        isActive
                          ? activeClass
                          : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50 dark:text-slate-400 dark:hover:text-slate-200 dark:hover:bg-white/[0.03]'
                      }`
                    }
                  >
                    <div className="flex items-center gap-2.5">
                      <item.icon className="w-4 h-4 shrink-0 transition-colors" />
                      <span>{item.name}</span>
                    </div>
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </div>

        {/* User Footer */}
        <div className="p-3 border-t border-slate-100 dark:border-white/[0.06] bg-slate-50/50 dark:bg-obsidian-950/40">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5 overflow-hidden">
              <div className="w-7 h-7 rounded-md bg-slate-200 dark:bg-obsidian-800 border border-slate-300/60 dark:border-white/[0.08] flex items-center justify-center font-mono text-[11px] font-semibold text-slate-700 dark:text-slate-300">
                {user?.full_name?.charAt(0) || 'U'}
              </div>
              <div className="truncate">
                <p className="text-xs font-semibold text-slate-800 dark:text-slate-200 truncate">{user?.full_name}</p>
                <p className="text-[10px] font-mono text-slate-400 uppercase tracking-wider">{userRole}</p>
              </div>
            </div>
            <button
              onClick={logout}
              title="Log Out"
              className="p-1.5 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 rounded-md hover:bg-slate-100 dark:hover:bg-obsidian-800 transition"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
};
