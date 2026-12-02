import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import {
  LayoutDashboard,
  ShoppingCart,
  Receipt,
  Package,
  FolderTree,
  Boxes,
  Clock,
  CalendarDays,
  History,
  Users,
  Layers,
  TrendingUp,
  Sparkles,
  BarChart3,
  Bell,
  Briefcase,
  ClipboardCheck,
  UserCog,
  Store,
  FileSearch,
  UserCircle,
} from 'lucide-react';
import { Sidebar } from '../Sidebar';
import { TopNav } from '../TopNav';
import { FloatingAssistant } from '../FloatingAssistant';

const MANAGER_NAV_SECTIONS = [
  {
    title: 'Operations Command',
    items: [
      { name: 'Manager Dashboard', path: '/manager/dashboard', icon: LayoutDashboard, end: true },
      { name: 'POS Oversight', path: '/manager/pos', icon: ShoppingCart },
      { name: 'Sales Analytics & History', path: '/manager/sales', icon: Receipt },
    ],
  },
  {
    title: 'Inventory & Merchandising',
    items: [
      { name: 'Product Management', path: '/manager/products', icon: Package },
      { name: 'Categories', path: '/manager/categories', icon: FolderTree },
      { name: 'Inventory Management', path: '/manager/inventory', icon: Boxes },
      { name: 'Batches & Expiry', path: '/manager/batches', icon: Clock },
      { name: 'Activity Calendar', path: '/manager/calendar', icon: CalendarDays },
      { name: 'Stock Ledger', path: '/manager/movements', icon: History },
    ],
  },
  {
    title: 'Supply & Procurement',
    items: [
      { name: 'Suppliers', path: '/manager/suppliers', icon: Users },
      { name: 'Purchase Orders', path: '/manager/purchases', icon: Layers },
    ],
  },
  {
    title: 'Intelligence & Copilot',
    items: [
      { name: 'Demand Forecasting & ROP', path: '/manager/forecasting', icon: TrendingUp },
      { name: 'AI Copilot & Simulator', path: '/manager/ai-assistant', icon: Sparkles },
      { name: 'Sales & Stock Reports', path: '/manager/reports', icon: BarChart3 },
      { name: 'Inventory Alerts', path: '/manager/notifications', icon: Bell },
    ],
  },
  {
    title: 'Recruitment & Team',
    items: [
      { name: 'Vacancies', path: '/manager/vacancies', icon: Briefcase },
      { name: 'Applications', path: '/manager/applications', icon: ClipboardCheck },
      { name: 'Staff Management', path: '/manager/staff', icon: UserCog },
      { name: 'Store Profile', path: '/manager/store', icon: Store },
      { name: 'Store Audit Logs', path: '/manager/audit-logs', icon: FileSearch },
      { name: 'My Profile', path: '/manager/profile', icon: UserCircle },
    ],
  },
];

export const ManagerLayout = () => {
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50/70 dark:bg-obsidian-950 text-slate-900 dark:text-slate-100 font-sans">
      <Sidebar
        isOpen={isMobileSidebarOpen}
        onClose={() => setIsMobileSidebarOpen(false)}
        navSections={MANAGER_NAV_SECTIONS}
        portalName="StockSense"
        portalSubtitle="Operations Suite"
        accentGradient="bg-gradient-to-br from-emerald-500 to-teal-700"
        activeClass="bg-emerald-500/10 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-400 font-semibold border-l-2 border-emerald-500 pl-2"
      />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <TopNav
          onToggleMobileMenu={() => setIsMobileSidebarOpen((prev) => !prev)}
          portalBadge="MANAGER PORTAL"
          portalBadgeVariant="primary"
          searchPath="/manager/products"
          notificationsPath="/manager/notifications"
          profilePath="/manager/profile"
          allowStoreSwitch={true}
        />
        <main className="flex-1 overflow-y-auto p-4 sm:p-5 md:p-7">
          <Outlet />
        </main>
      </div>
      <FloatingAssistant />
    </div>
  );
};
