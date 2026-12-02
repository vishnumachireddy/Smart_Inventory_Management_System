import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import { getPortalDashboard, getPortalLoginByRole, getUserRole } from './utils/portal';

// Three Isolated Portal Layouts (STAFF, MANAGER, PLATFORM_ADMIN)
import { StaffLayout } from './components/layouts/StaffLayout';
import { ManagerLayout } from './components/layouts/ManagerLayout';
import { PlatformLayout } from './components/layouts/PlatformLayout';

// Public & Portal Auth Pages
import { Landing } from './pages/Landing';
import { Register } from './pages/Register';
import { ActivateAccount } from './pages/ActivateAccount';
import { StaffLogin } from './pages/auth/StaffLogin';
import { ManagerLogin } from './pages/auth/ManagerLogin';
import { PlatformLogin } from './pages/auth/PlatformLogin';
import { Forbidden403 } from './pages/Forbidden403';

// Staff Portal & Public Staff Onboarding Pages
import { StaffDashboard } from './pages/staff/StaffDashboard';
import { StaffRegister } from './pages/staff/StaffRegister';
import { StaffVacancyApply } from './pages/staff/StaffVacancyApply';
import { StaffVerifyEmail } from './pages/staff/StaffVerifyEmail';
import { StaffApplicationStatus } from './pages/staff/StaffApplicationStatus';

// Manager Portal Pages
import { Dashboard as ManagerDashboard } from './pages/Dashboard';
import { Categories } from './pages/Categories';
import { Movements } from './pages/Movements';
import { InventoryCalendar } from './pages/InventoryCalendar';
import { Suppliers } from './pages/Suppliers';
import { Purchases } from './pages/Purchases';
import { AIInsights } from './pages/AIInsights';
import { AIAssistant } from './pages/AIAssistant';
import { Reports } from './pages/Reports';
import { ManagerTeam } from './pages/manager/ManagerTeam';
import { ManagerVacancies } from './pages/manager/ManagerVacancies';
import { ManagerApplications } from './pages/manager/ManagerApplications';
import { ManagerStaffRequests } from './pages/manager/ManagerStaffRequests';
import { ManagerStoreProfile } from './pages/manager/ManagerStoreProfile';
import { ManagerAuditLogs } from './pages/manager/ManagerAuditLogs';

// Platform Admin Portal Pages
import { PlatformDashboard } from './pages/platform/PlatformDashboard';
import { PlatformApplications } from './pages/platform/PlatformApplications';
import { PlatformApplicationDetail } from './pages/platform/PlatformApplicationDetail';
import { PlatformRecruitment } from './pages/platform/PlatformRecruitment';
import { PlatformStaffRequests } from './pages/platform/PlatformStaffRequests';
import { PlatformStores } from './pages/platform/PlatformStores';
import { PlatformStoreDetail } from './pages/platform/PlatformStoreDetail';
import { PlatformUsers } from './pages/platform/PlatformUsers';

// Operational Views (rendered strictly inside isolated portal layouts)
import { Products } from './pages/Products';
import { Inventory } from './pages/Inventory';
import { Batches } from './pages/Batches';
import { POS } from './pages/POS';
import { SalesHistory } from './pages/SalesHistory';
import { Notifications } from './pages/Notifications';
import { ProfileSettings } from './pages/ProfileSettings';

const FullscreenSpinner = () => (
  <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-obsidian-950">
    <div className="w-8 h-8 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
  </div>
);

const PortalGuard = ({ allowedRole, portalLabel, children }) => {
  const { isAuthenticated, loading, user } = useAuth();

  if (loading) {
    return <FullscreenSpinner />;
  }

  if (!isAuthenticated) {
    return <Navigate to={getPortalLoginByRole(allowedRole)} replace />;
  }

  const userRole = getUserRole(user);
  if (userRole !== allowedRole) {
    return <Forbidden403 requiredPortal={portalLabel} />;
  }

  return children;
};

const RootEntry = () => {
  const { isAuthenticated, loading, user } = useAuth();
  if (loading) return <FullscreenSpinner />;
  if (isAuthenticated) {
    const role = getUserRole(user);
    return <Navigate to={getPortalDashboard(role)} replace />;
  }
  return <Landing />;
};

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public Entry, Store Onboarding Application & Account Activation */}
            <Route path="/" element={<RootEntry />} />
            <Route path="/landing" element={<Landing />} />
            <Route path="/register" element={<Register />} />
            <Route path="/activate" element={<ActivateAccount />} />
            <Route path="/403" element={<Forbidden403 />} />
            <Route path="/login" element={<Navigate to="/landing" replace />} />

            {/* Strictly Three Independent Login Portals + Public Staff Onboarding */}
            <Route path="/staff/login" element={<StaffLogin />} />
            <Route path="/staff/register" element={<StaffRegister />} />
            <Route path="/staff/apply/:vacancyId" element={<StaffVacancyApply />} />
            <Route path="/staff/verify-email" element={<StaffVerifyEmail />} />
            <Route path="/staff/application-status" element={<StaffApplicationStatus />} />
            <Route path="/manager/login" element={<ManagerLogin />} />
            <Route path="/platform/login" element={<PlatformLogin />} />

            {/* ============================================================== */}
            {/* PLATFORM ADMIN PORTAL (/platform/*)                            */}
            {/* ============================================================== */}
            <Route
              path="/platform"
              element={
                <PortalGuard allowedRole="platform_admin" portalLabel="Platform Admin">
                  <PlatformLayout />
                </PortalGuard>
              }
            >
              <Route index element={<Navigate to="/platform/dashboard" replace />} />
              <Route path="dashboard" element={<PlatformDashboard />} />
              <Route path="applications" element={<PlatformApplications />} />
              <Route path="applications/:id" element={<PlatformApplicationDetail />} />
              <Route path="recruitment" element={<PlatformRecruitment />} />
              <Route path="staff-requests" element={<PlatformStaffRequests />} />
              <Route path="stores" element={<PlatformStores />} />
              <Route path="stores/:id" element={<PlatformStoreDetail />} />
              <Route path="users" element={<PlatformUsers />} />
              <Route path="ai-assistant" element={<AIAssistant />} />
            </Route>

            {/* ============================================================== */}
            {/* STAFF PORTAL (/staff/*)                                        */}
            {/* ============================================================== */}
            <Route
              path="/staff"
              element={
                <PortalGuard allowedRole="staff" portalLabel="Staff">
                  <StaffLayout />
                </PortalGuard>
              }
            >
              <Route index element={<Navigate to="/staff/dashboard" replace />} />
              <Route path="dashboard" element={<StaffDashboard />} />
              <Route path="pos" element={<POS />} />
              <Route path="products" element={<Products />} />
              <Route path="inventory" element={<Inventory />} />
              <Route path="batches" element={<Batches />} />
              <Route path="sales" element={<SalesHistory />} />
              <Route path="ai-assistant" element={<AIAssistant />} />
              <Route path="notifications" element={<Notifications />} />
              <Route path="profile" element={<ProfileSettings />} />
            </Route>

            {/* ============================================================== */}
            {/* MANAGER PORTAL (/manager/*)                                    */}
            {/* ============================================================== */}
            <Route
              path="/manager"
              element={
                <PortalGuard allowedRole="manager" portalLabel="Manager">
                  <ManagerLayout />
                </PortalGuard>
              }
            >
              <Route index element={<Navigate to="/manager/dashboard" replace />} />
              <Route path="dashboard" element={<ManagerDashboard />} />
              <Route path="pos" element={<POS />} />
              <Route path="sales" element={<SalesHistory />} />
              <Route path="products" element={<Products />} />
              <Route path="categories" element={<Categories />} />
              <Route path="inventory" element={<Inventory />} />
              <Route path="batches" element={<Batches />} />
              <Route path="calendar" element={<InventoryCalendar />} />
              <Route path="movements" element={<Movements />} />
              <Route path="suppliers" element={<Suppliers />} />
              <Route path="purchases" element={<Purchases />} />
              <Route path="forecasting" element={<AIInsights />} />
              <Route path="ai-assistant" element={<AIAssistant />} />
              <Route path="copilot" element={<AIAssistant />} />
              <Route path="reports" element={<Reports />} />
              <Route path="notifications" element={<Notifications />} />
              <Route path="team" element={<ManagerTeam />} />
              <Route path="staff" element={<ManagerTeam />} />
              <Route path="vacancies" element={<ManagerVacancies />} />
              <Route path="applications" element={<ManagerApplications />} />
              <Route path="staff-requests" element={<ManagerStaffRequests />} />
              <Route path="users" element={<Navigate to="/manager/staff" replace />} />
              <Route path="store" element={<ManagerStoreProfile />} />
              <Route path="audit-logs" element={<ManagerAuditLogs />} />
              <Route path="profile" element={<ProfileSettings />} />
            </Route>

            {/* Operational path redirects guarded by PortalGuard */}
            <Route path="/pos" element={<Navigate to="/staff/pos" replace />} />
            <Route path="/purchases" element={<Navigate to="/manager/purchases" replace />} />
            <Route path="/ai-insights" element={<Navigate to="/manager/forecasting" replace />} />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}
