import React from 'react';
import { Briefcase } from 'lucide-react';
import { PortalLoginShell } from '../../components/auth/PortalLoginShell';

export const ManagerLogin = () => {
  return (
    <PortalLoginShell
      portalTitle="Operations & Merchandising Portal"
      portalSubtitle="Command store inventory, supplier contracts, purchase order intake, and machine-learning demand forecasting."
      portalBadge="MANAGER SUITE"
      endpoint="/auth/manager-login"
      redirectPath="/manager/dashboard"
      accentGradient="bg-gradient-to-br from-emerald-500 to-teal-700"
      accentBadgeClass="bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/25"
      accentBorderClass="border-t-4 border-t-emerald-500"
      icon={Briefcase}
      capabilities={[
        'Product catalog, categories, and multi-supplier procurement',
        'FEFO batch tracking, activity calendar, and audit movements',
        'ML demand forecasting & automated reorder recommendations',
        'AI Operations Copilot & replenishment decision simulator',
      ]}
      forgotPasswordHelp="Contact a StockSense Platform Administrator to rotate or reset your Store Manager access credentials."
    />
  );
};
