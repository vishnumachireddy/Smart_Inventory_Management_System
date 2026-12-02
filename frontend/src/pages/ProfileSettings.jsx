import React, { useState } from 'react';
import { UserCircle, Lock, Store, ShieldCheck, Check, AlertCircle } from 'lucide-react';
import api from '../services/api';
import { useAuth } from '../context/AuthContext';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { getUserRole } from '../utils/portal';

export const ProfileSettings = () => {
  const { user, currentStore } = useAuth();
  const role = (getUserRole(user) || 'staff').toUpperCase();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [email, setEmail] = useState(user?.email || '');
  const [profileSaving, setProfileSaving] = useState(false);
  const [profileMessage, setProfileMessage] = useState(null);

  const [oldPassword, setOldPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwdSaving, setPwdSaving] = useState(false);
  const [pwdMessage, setPwdMessage] = useState(null);

  const handleUpdateProfile = async (e) => {
    e.preventDefault();
    setProfileSaving(true);
    setProfileMessage(null);
    try {
      const res = await api.put('/auth/profile', { full_name: fullName, email });
      const storage = localStorage.getItem('stocksense_access_token') ? localStorage : sessionStorage;
      storage.setItem('stocksense_user', JSON.stringify(res.data));
      setProfileMessage({ type: 'success', text: 'Profile details updated successfully.' });
    } catch (err) {
      setProfileMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to update profile.',
      });
    } finally {
      setProfileSaving(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setPwdSaving(true);
    setPwdMessage(null);
    try {
      await api.put('/auth/change-password', {
        old_password: oldPassword,
        new_password: newPassword,
      });
      setOldPassword('');
      setNewPassword('');
      setPwdMessage({ type: 'success', text: 'Password rotated successfully.' });
    } catch (err) {
      setPwdMessage({
        type: 'error',
        text: err.response?.data?.detail || 'Failed to change password.',
      });
    } finally {
      setPwdSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl font-sans">
      <div className="pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
          Account Profile & Credentials
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Manage your personal contact information and rotate your account password.
        </p>
      </div>

      {/* Identity Overview */}
      <div className="p-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3.5">
          <div className="w-12 h-12 rounded-xl bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 flex items-center justify-center font-mono font-bold text-lg">
            {user?.full_name?.charAt(0) || 'U'}
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">{user?.full_name}</h2>
              <Badge variant={role === 'PLATFORM_ADMIN' ? 'purple' : role === 'MANAGER' ? 'primary' : 'info'} size="sm">
                {role}
              </Badge>
            </div>
            <p className="text-xs font-mono text-slate-400 mt-0.5">@{user?.username} • {user?.email}</p>
          </div>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400 font-mono bg-slate-50 dark:bg-obsidian-850 px-3 py-2 rounded-lg border border-slate-200/60 dark:border-white/[0.06]">
          <Store className="w-3.5 h-3.5 text-emerald-500" />
          <span>{currentStore?.name || 'Central Supermarket'}</span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Profile Form */}
        <Card title="Personal Identity" subtitle="Update display name and contact email">
          <form onSubmit={handleUpdateProfile} className="space-y-4">
            {profileMessage && (
              <div className={`p-2.5 rounded-lg text-xs flex items-center gap-2 ${
                profileMessage.type === 'success'
                  ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/50'
                  : 'bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/50'
              }`}>
                {profileMessage.type === 'success' ? <Check className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
                <span>{profileMessage.text}</span>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <Button type="submit" loading={profileSaving} icon={UserCircle}>
              Save Profile Changes
            </Button>
          </form>
        </Card>

        {/* Password Rotation */}
        <Card title="Security & Password" subtitle="Rotate your portal authentication password">
          <form onSubmit={handleChangePassword} className="space-y-4">
            {pwdMessage && (
              <div className={`p-2.5 rounded-lg text-xs flex items-center gap-2 ${
                pwdMessage.type === 'success'
                  ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/50'
                  : 'bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800/50'
              }`}>
                {pwdMessage.type === 'success' ? <Check className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
                <span>{pwdMessage.text}</span>
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">Current Password</label>
              <input
                type="password"
                required
                value={oldPassword}
                onChange={(e) => setOldPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300 mb-1">New Password (min 6 chars)</label>
              <input
                type="password"
                required
                minLength={6}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3 py-2 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
              />
            </div>

            <Button type="submit" variant="secondary" loading={pwdSaving} icon={Lock}>
              Update Password
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
};
