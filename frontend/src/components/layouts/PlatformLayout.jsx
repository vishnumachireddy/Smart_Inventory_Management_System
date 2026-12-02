import React, { useState } from 'react';
import { Outlet } from 'react-router-dom';
import {
  LayoutDashboard,
  Briefcase,
  ClipboardList,
  UserCheck,
  Store,
  Users,
  Sparkles,
} from 'lucide-react';
import { Sidebar } from '../Sidebar';
import { TopNav } from '../TopNav';
import { FloatingAssistant } from '../FloatingAssistant';

const PLATFORM_NAV_SECTIONS = [
  {
    title: 'Platform Governance',
    items: [
      { name: 'Platform Dashboard', path: '/platform/dashboard', icon: LayoutDashboard, end: true },
      { name: 'Store Applications', path: '/platform/applications', icon: ClipboardList },
      { name: 'Global Recruitment', path: '/platform/recruitment', icon: Briefcase },
      { name: 'Staff Requests', path: '/platform/staff-requests', icon: UserCheck },
      { name: 'Platform AI Copilot', path: '/platform/ai-assistant', icon: Sparkles },
    ],
  },
  {
    title: 'Tenant Network',
    items: [
      { name: 'Registered Stores', path: '/platform/stores', icon: Store },
      { name: 'Platform Accounts', path: '/platform/users', icon: Users },
    ],
  },
];

export const PlatformLayout = () => {
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50/70 dark:bg-obsidian-950 text-slate-900 dark:text-slate-100 font-sans">
      <Sidebar
        isOpen={isMobileSidebarOpen}
        onClose={() => setIsMobileSidebarOpen(false)}
        navSections={PLATFORM_NAV_SECTIONS}
        portalName="StockSense"
        portalSubtitle="Platform Control"
        accentGradient="bg-gradient-to-br from-indigo-500 to-purple-700"
        activeClass="bg-indigo-500/10 text-indigo-700 dark:bg-indigo-500/15 dark:text-indigo-400 font-semibold border-l-2 border-indigo-500 pl-2"
      />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <TopNav
          onToggleMobileMenu={() => setIsMobileSidebarOpen((prev) => !prev)}
          portalBadge="PLATFORM ADMIN"
          portalBadgeVariant="purple"
          searchPath={null}
          notificationsPath={null}
          profilePath={null}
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
