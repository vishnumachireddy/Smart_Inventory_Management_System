import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ShieldAlert, ArrowLeft, LogOut } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { getPortalDashboard, getUserRole } from '../utils/portal';
import { Button } from '../components/common/UIComponents';

export const Forbidden403 = ({ requiredPortal }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const role = getUserRole(user);
  const homePath = getPortalDashboard(role);

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-obsidian-950 p-6 font-sans">
      <div className="w-full max-w-md bg-white dark:bg-obsidian-900 border border-rose-200 dark:border-rose-900/50 rounded-2xl p-8 shadow-card text-center">
        <div className="w-12 h-12 rounded-xl bg-rose-500/10 text-rose-600 dark:text-rose-400 border border-rose-500/20 flex items-center justify-center mx-auto mb-4">
          <ShieldAlert className="w-6 h-6" />
        </div>
        <div className="text-[11px] font-mono font-bold uppercase tracking-widest text-rose-600 dark:text-rose-400 mb-1">
          HTTP 403 • Portal Isolation Enforced
        </div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
          Access Denied
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-2 leading-relaxed">
          {requiredPortal
            ? `This route belongs to the ${requiredPortal} Portal. Your current authenticated identity (${role ? role.toUpperCase() : 'Guest'}) is not authorized to view or operate this portal.`
            : 'You do not have permission to access this portal resource.'}
        </p>

        <div className="mt-6 flex flex-col sm:flex-row gap-2.5 justify-center">
          <Button
            variant="primary"
            onClick={() => navigate(homePath, { replace: true })}
            icon={ArrowLeft}
          >
            Go to My Portal
          </Button>
          {user && (
            <Button
              variant="outline"
              onClick={logout}
              icon={LogOut}
            >
              Sign Out
            </Button>
          )}
        </div>
      </div>
    </div>
  );
};
