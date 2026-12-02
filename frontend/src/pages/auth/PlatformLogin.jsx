import React from 'react';
import { Shield } from 'lucide-react';
import { PortalLoginShell } from '../../components/auth/PortalLoginShell';

export const PlatformLogin = () => {
  return (
    <PortalLoginShell
      portalTitle="Platform Governance Portal"
      portalSubtitle="Review store onboarding applications, provision isolated retail tenants, and oversee global StockSense operations."
      portalBadge="PLATFORM ADMIN"
      endpoint="/auth/platform-login"
      redirectPath="/platform/dashboard"
      accentGradient="bg-gradient-to-br from-indigo-500 to-purple-700"
      accentBadgeClass="bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/25"
      accentBorderClass="border-t-4 border-t-indigo-500"
      icon={Shield}
      capabilities={[
        'Approve, reject, or request additional info on Store Applications',
        'Provision isolated multi-tenant Stores with unique Store Codes',
        'Issue single-use, time-limited Store Manager activation links',
        'Monitor platform-wide tenant health and audit compliance logs',
      ]}
      forgotPasswordHelp="Platform root credentials can only be rotated by infrastructure administrators."
    />
  );
};
