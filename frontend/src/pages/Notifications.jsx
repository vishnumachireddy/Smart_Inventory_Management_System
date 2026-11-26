import React, { useState, useEffect } from 'react';
import { Bell, CheckCheck, AlertTriangle, Clock, ShoppingCart } from 'lucide-react';
import api from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';

export const Notifications = () => {
  const [notifications, setNotifications] = useState([]);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);

  const fetchNotifs = async () => {
    setLoading(true);
    try {
      const res = await api.get(`/notifications?unread_only=${unreadOnly}&limit=50`);
      setNotifications(res.data);
    } catch (err) {
      console.error('Failed to load notifications:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNotifs();
  }, [unreadOnly]);

  const markAllRead = async () => {
    try {
      await api.put('/notifications/read-all');
      fetchNotifs();
    } catch (err) {
      console.error('Error marking all read:', err);
    }
  };

  const getPriorityBadge = (p) => {
    switch (p) {
      case 'urgent':
        return <Badge variant="danger" size="sm">URGENT</Badge>;
      case 'high':
        return <Badge variant="warning" size="sm">HIGH</Badge>;
      default:
        return <Badge variant="primary" size="sm">MEDIUM</Badge>;
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-slate-900 dark:text-white tracking-tight">
            Notification Center & Smart Alerts
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Automated notifications triggered by stock minimums, near-expiry dates, and pending purchase orders.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => setUnreadOnly(!unreadOnly)}>
            {unreadOnly ? 'Show All' : 'Show Unread Only'}
          </Button>
          <Button variant="secondary" size="sm" onClick={markAllRead} icon={CheckCheck}>
            Mark All Read
          </Button>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-sm divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden">
        {notifications.length === 0 ? (
          <div className="p-12 text-center text-xs text-slate-400">
            No active alerts matching your filter.
          </div>
        ) : (
          notifications.map((n) => (
            <div
              key={n.id}
              className={`p-5 flex items-start justify-between gap-4 transition ${
                n.is_read ? 'opacity-60' : 'bg-slate-50/50 dark:bg-slate-800/20'
              }`}
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <h4 className="text-xs font-bold text-slate-900 dark:text-white">{n.title}</h4>
                  {getPriorityBadge(n.priority)}
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300">{n.message}</p>
                <span className="text-[10px] text-slate-400 block">{new Date(n.created_at).toLocaleString()}</span>
              </div>
              {!n.is_read && (
                <button
                  onClick={async () => {
                    await api.put(`/notifications/${n.id}/read`);
                    fetchNotifs();
                  }}
                  className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline shrink-0"
                >
                  Dismiss
                </button>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};
