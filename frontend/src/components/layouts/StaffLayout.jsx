import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import {
  LayoutDashboard,
  ShoppingCart,
  Receipt,
  Search,
  Boxes,
  Clock,
  Bell,
  UserCircle,
  Sparkles,
} from 'lucide-react';
import { Sidebar } from '../Sidebar';
import { TopNav } from '../TopNav';
import { FloatingAssistant } from '../FloatingAssistant';

const STAFF_NAV_SECTIONS = [
  {
    title: 'Shift & Checkout',
    items: [
      { name: 'Staff Dashboard', path: '/staff/dashboard', icon: LayoutDashboard, end: true },
      { name: 'POS & Checkout', path: '/staff/pos', icon: ShoppingCart },
      { name: 'Sales History', path: '/staff/sales', icon: Receipt },
    ],
  },
  {
    title: 'Floor & Stock Lookup',
    items: [
      { name: 'Product & Barcode Lookup', path: '/staff/products', icon: Search },
      { name: 'Stock Availability', path: '/staff/inventory', icon: Boxes },
      { name: 'Batches & Expiry', path: '/staff/batches', icon: Clock },
    ],
  },
  {
    title: 'Alerts & Assistance',
    items: [
      { name: 'AI Assistant', path: '/staff/ai-assistant', icon: Sparkles },
      { name: 'Inventory Alerts', path: '/staff/notifications', icon: Bell },
      { name: 'Staff Profile', path: '/staff/profile', icon: UserCircle },
    ],
  },
];

export const StaffLayout = () => {
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50/70 dark:bg-obsidian-950 text-slate-900 dark:text-slate-100 font-sans">
      <Sidebar
        isOpen={isMobileSidebarOpen}
        onClose={() => setIsMobileSidebarOpen(false)}
        navSections={STAFF_NAV_SECTIONS}
        portalName="StockSense"
        portalSubtitle="Staff POS Terminal"
        accentGradient="bg-gradient-to-br from-blue-500 to-cyan-600"
        activeClass="bg-blue-500/10 text-blue-700 dark:bg-blue-500/15 dark:text-blue-400 font-semibold border-l-2 border-blue-500 pl-2"
      />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <TopNav
          onToggleMobileMenu={() => setIsMobileSidebarOpen((prev) => !prev)}
          portalBadge="STAFF PORTAL"
          portalBadgeVariant="info"
          searchPath="/staff/products"
          notificationsPath="/staff/notifications"
          profilePath="/staff/profile"
          allowStoreSwitch={false}
        />
        <main className="flex-1 overflow-y-auto p-4 sm:p-5 md:p-7">
          <Outlet />
        </main>
      </div>
      <FloatingAssistant />
    </div>
  );
};
