import React, { useState, useEffect } from 'react';
import { FolderTree, Plus, Edit2, Trash2, RotateCcw, Check, AlertCircle } from 'lucide-react';
import api from '../services/api';
import { Card, Button, Badge } from '../components/common/UIComponents';
import { Modal } from '../components/common/Modal';

export const Categories = () => {
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [editingCategory, setEditingCategory] = useState(null);
  const [formData, setFormData] = useState({ name: '', description: '' });
  const [statusFilter, setStatusFilter] = useState('all'); // 'all' | 'active' | 'inactive'
  const [message, setMessage] = useState('');

  const fetchCategories = async () => {
    setLoading(true);
    try {
      const res = await api.get('/categories');
      setCategories(res.data);
    } catch (err) {
      console.error('Failed to load categories:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchCategories();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    try {
      if (editingCategory) {
        await api.put(`/categories/${editingCategory.id}`, formData);
        setMessage(`Category '${formData.name}' updated.`);
      } else {
        await api.post('/categories', formData);
        setMessage(`Category '${formData.name}' created.`);
      }
      setIsModalOpen(false);
      setEditingCategory(null);
      setFormData({ name: '', description: '' });
      setTimeout(() => setMessage(''), 3000);
      fetchCategories();
    } catch (err) {
      alert(err.response?.data?.detail || 'Error saving category.');
    }
  };

  const handleSoftDelete = async (id, name) => {
    if (!window.confirm(`Are you sure you want to deactivate and soft-delete category '${name}'?`)) return;
    try {
      await api.delete(`/categories/${id}`);
      setMessage(`Category '${name}' deactivated (soft-deleted).`);
      setTimeout(() => setMessage(''), 3000);
      fetchCategories();
    } catch (err) {
      alert(err.response?.data?.detail || 'Cannot deactivate category.');
    }
  };

  const handleRestore = async (id, name) => {
    try {
      await api.put(`/categories/${id}/restore`);
      setMessage(`Category '${name}' reactivated.`);
      setTimeout(() => setMessage(''), 3000);
      fetchCategories();
    } catch (err) {
      alert(err.response?.data?.detail || 'Cannot reactivate category.');
    }
  };

  const filteredCategories = categories.filter((c) => {
    if (statusFilter === 'active') return c.is_active;
    if (statusFilter === 'inactive') return !c.is_active;
    return true;
  });

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
            Category Management & Classification
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Organize products into departments with real-time stock and sales tracking.
          </p>
        </div>
        <Button
          onClick={() => {
            setEditingCategory(null);
            setFormData({ name: '', description: '' });
            setIsModalOpen(true);
          }}
          icon={Plus}
        >
          Add Category
        </Button>
      </div>

      {message && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 flex items-center gap-2.5 text-xs text-emerald-700 dark:text-emerald-300 font-medium">
          <Check className="w-4 h-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
          <span>{message}</span>
        </div>
      )}

      {/* Filter Tabs */}
      <div className="flex items-center gap-2">
        <div className="flex rounded-lg border border-slate-200/80 dark:border-white/[0.08] p-0.5 bg-slate-50 dark:bg-obsidian-900 text-xs">
          {[
            { id: 'all', label: `All (${categories.length})` },
            { id: 'active', label: `Active (${categories.filter((c) => c.is_active).length})` },
            { id: 'inactive', label: `Soft-Deleted (${categories.filter((c) => !c.is_active).length})` },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1 rounded-md font-medium transition ${
                statusFilter === tab.id
                  ? 'bg-white dark:bg-obsidian-800 text-slate-900 dark:text-white shadow-2xs ring-1 ring-slate-200/80 dark:ring-white/[0.08]'
                  : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filteredCategories.map((c) => (
          <div
            key={c.id}
            className={`p-5 bg-white dark:bg-obsidian-900 border rounded-xl shadow-subtle hover:border-slate-300 dark:hover:border-white/[0.15] transition flex flex-col justify-between ${
              !c.is_active
                ? 'opacity-65 border-dashed border-rose-300 dark:border-rose-900/60'
                : 'border-slate-200/80 dark:border-white/[0.08]'
            }`}
          >
            <div>
              <div className="flex items-center justify-between mb-3">
                <div className="w-8 h-8 rounded-lg bg-slate-100 dark:bg-obsidian-800 text-slate-700 dark:text-slate-300 flex items-center justify-center">
                  <FolderTree className="w-4 h-4" />
                </div>
                <div className="flex items-center gap-1.5">
                  <Badge variant={c.is_active ? 'success' : 'danger'} size="sm">
                    {c.is_active ? 'Active' : 'Soft-Deleted'}
                  </Badge>
                  <Badge variant="neutral" size="sm">
                    {c.product_count} Products
                  </Badge>
                </div>
              </div>
              <h3 className="font-semibold text-sm text-slate-900 dark:text-white">{c.name}</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 line-clamp-2">
                {c.description || 'No description provided.'}
              </p>
            </div>

            <div className="mt-5 pt-3 border-t border-slate-100 dark:border-white/[0.04] flex items-center justify-between">
              <span className="text-[10px] text-slate-400 font-mono">/{c.slug}</span>
              <div className="flex items-center gap-1">
                {c.is_active ? (
                  <>
                    <button
                      onClick={() => {
                        setEditingCategory(c);
                        setFormData({ name: c.name, description: c.description || '' });
                        setIsModalOpen(true);
                      }}
                      title="Edit Category"
                      className="p-1 rounded-md text-slate-400 hover:text-slate-700 dark:hover:text-slate-200 hover:bg-slate-100 dark:hover:bg-obsidian-800 transition"
                    >
                      <Edit2 className="w-3.5 h-3.5" />
                    </button>
                    <button
                      onClick={() => handleSoftDelete(c.id, c.name)}
                      title="Soft Delete Category"
                      className="p-1 rounded-md text-slate-400 hover:text-rose-600 hover:bg-slate-100 dark:hover:bg-obsidian-800 transition"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                    </button>
                  </>
                ) : (
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => handleRestore(c.id, c.name)}
                    icon={RotateCcw}
                  >
                    Restore
                  </Button>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>

      <Modal
        isOpen={isModalOpen}
        onClose={() => setIsModalOpen(false)}
        title={editingCategory ? 'Edit Category' : 'Create Category'}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold mb-1 text-slate-700 dark:text-slate-300">Category Name *</label>
            <input
              type="text"
              required
              value={formData.name}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              placeholder="Beverages"
              className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1 text-slate-700 dark:text-slate-300">Description</label>
            <textarea
              rows={3}
              value={formData.description}
              onChange={(e) => setFormData({ ...formData, description: e.target.value })}
              placeholder="Soft drinks, cold brews, and packaged beverages..."
              className="w-full px-3 py-2 rounded-xl text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-emerald-500"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2 border-t border-slate-100 dark:border-white/[0.06]">
            <Button variant="outline" onClick={() => setIsModalOpen(false)}>Cancel</Button>
            <Button type="submit">{editingCategory ? 'Save Changes' : 'Create Category'}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
