import React, { useState, useEffect } from 'react';
import { Search, RefreshCw } from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';

export const ManagerAuditLogs = () => {
  const [logs, setLogs] = useState([]);
  const [filter, setFilter] = useState('');
  const [loading, setLoading] = useState(true);

  const loadLogs = async () => {
    setLoading(true);
    try {
      const url = filter
        ? `/auth/manager/audit-logs?limit=150&action=${encodeURIComponent(filter)}`
        : '/auth/manager/audit-logs?limit=150';
      const res = await api.get(url);
      setLogs(res.data || []);
    } catch (err) {
      console.error('Failed to fetch store audit logs:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLogs();
  }, [filter]);

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Store Activity &amp; Audit Logs
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Audit trail of sign-ins, Staff account updates, and store configuration events for your assigned store.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadLogs} icon={RefreshCw}>
          Refresh Logs
        </Button>
      </div>

      <div className="p-3 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="Filter by action (e.g. PORTAL_LOGIN, STAFF_INVITED, STORE_UPDATED)..."
            className="w-full pl-9 pr-3 py-1.5 rounded-lg text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none"
          />
        </div>
      </div>

      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-subtle overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Timestamp</th>
                <th className="px-5 py-3">Action</th>
                <th className="px-5 py-3">Actor</th>
                <th className="px-5 py-3">Store Scope</th>
                <th className="px-5 py-3">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={5} className="p-8 text-center text-slate-400">Loading store audit trail...</td></tr>
              ) : logs.length === 0 ? (
                <tr><td colSpan={5} className="p-8 text-center text-slate-400">No audit events match filter.</td></tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/60 dark:hover:bg-white/[0.02] transition">
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-500 whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-5 py-3">
                      <Badge
                        variant={
                          log.action.includes('DELETED') || log.action.includes('ARCHIVED')
                            ? 'danger'
                            : log.action.includes('STAFF')
                            ? 'warning'
                            : 'info'
                        }
                        size="sm"
                      >
                        {log.action}
                      </Badge>
                    </td>
                    <td className="px-5 py-3">
                      <div className="font-semibold text-slate-900 dark:text-white">{log.user_name}</div>
                      {log.user_email && <div className="text-[10px] font-mono text-slate-400">{log.user_email}</div>}
                    </td>
                    <td className="px-5 py-3 text-slate-600 dark:text-slate-400">{log.store_name}</td>
                    <td className="px-5 py-3 font-mono text-[11px] text-slate-500">
                      {log.entity_type}#{log.entity_id || '—'} {log.details ? JSON.stringify(log.details) : ''}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
