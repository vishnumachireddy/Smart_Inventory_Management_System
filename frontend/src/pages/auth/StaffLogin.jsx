import React from 'react';
import { Link } from 'react-router-dom';
import { UserCheck, UserPlus, ClipboardCheck } from 'lucide-react';
import { PortalLoginShell } from '../../components/auth/PortalLoginShell';

export const StaffLogin = () => {
  return (
    <PortalLoginShell
      portalTitle="Staff POS & Floor Portal"
      portalSubtitle="Fast checkout register, instant barcode lookup, shelf batch visibility, and daily shift operations."
      portalBadge="STAFF TERMINAL"
      endpoint="/auth/staff-login"
      redirectPath="/staff/dashboard"
      accentGradient="bg-gradient-to-br from-blue-500 to-cyan-600"
      accentBadgeClass="bg-blue-500/10 text-blue-600 dark:text-blue-400 border-blue-500/25"
      accentBorderClass="border-t-4 border-t-blue-500"
      icon={UserCheck}
      capabilities={[
        'High-speed POS billing with automatic FEFO batch allocation',
        'Real-time product search, SKU & barcode price checks',
        'Floor stock availability & expiry alerts',
        'Shift receipt lookup and cashier transaction history',
      ]}
      forgotPasswordHelp="Staff passwords are managed centrally. Contact your Store Manager or Platform Administrator to reset your credentials."
      portalActions={
        <div className="space-y-3">
          <Link
            to="/staff/register"
            className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow-sm transition"
          >
            <UserPlus className="w-4 h-4" />
            <span>Register as Staff</span>
          </Link>
          <div className="flex items-center justify-between text-xs text-slate-500 dark:text-slate-400 pt-1">
            <span>Already applied?</span>
            <Link
              to="/staff/application-status"
              className="inline-flex items-center gap-1 font-medium text-blue-600 dark:text-blue-400 hover:underline"
            >
              <ClipboardCheck className="w-3.5 h-3.5" />
              <span>Check registration status</span>
            </Link>
          </div>
        </div>
      }
    />
  );
};
