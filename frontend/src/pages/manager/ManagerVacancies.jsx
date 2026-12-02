import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  Briefcase,
  Check,
  Edit2,
  Eye,
  PauseCircle,
  PlayCircle,
  Plus,
  RefreshCw,
  Search,
  Send,
  XCircle,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { Modal } from '../../components/common/Modal';
import { useAuth } from '../../context/AuthContext';

const STATUS_BADGE = {
  DRAFT: { variant: 'neutral', label: 'Draft' },
  PUBLISHED: { variant: 'success', label: 'Published' },
  PAUSED: { variant: 'warning', label: 'Paused' },
  CLOSED: { variant: 'danger', label: 'Closed' },
  EXPIRED: { variant: 'neutral', label: 'Expired' },
  FULL: { variant: 'info', label: 'Full' },
};

const EMPLOYMENT_TYPES = ['Full-time', 'Part-time', 'Temporary', 'Contract'];

const emptyForm = {
  job_title: '',
  openings_total: '1',
  job_description: '',
  responsibilities: '',
  required_skills: '',
  employment_type: 'Full-time',
  application_deadline: '',
  min_age: '',
  max_age: '',
  min_experience: '',
  preferred_qualifications: '',
  working_hours: '',
  salary_range: '',
  additional_requirements: '',
  publish_immediately: true,
};

export const ManagerVacancies = () => {
  const navigate = useNavigate();
  const { currentStore } = useAuth();
  const [vacancies, setVacancies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState('');
  const [search, setSearch] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Create / Edit modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);

  const loadVacancies = async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = {};
      if (statusFilter) params.status = statusFilter;
      if (search.trim()) params.search = search.trim();
      const res = await api.get('/manager/vacancies', { params });
      setVacancies(res.data || []);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to load store vacancies.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadVacancies();
  }, [statusFilter, currentStore?.id]);

  const openCreateModal = () => {
    setEditingId(null);
    const defaultDeadline = new Date(Date.now() + 14 * 86400 * 1000).toISOString().slice(0, 16);
    setForm({ ...emptyForm, application_deadline: defaultDeadline });
    setErrorMsg('');
    setModalOpen(true);
  };

  const openEditModal = (v) => {
    setEditingId(v.id);
    setForm({
      job_title: v.job_title || '',
      openings_total: String(v.openings_total || 1),
      job_description: v.job_description || '',
      responsibilities: v.responsibilities || '',
      required_skills: v.required_skills || '',
      employment_type: v.employment_type || 'Full-time',
      application_deadline: v.application_deadline ? new Date(v.application_deadline).toISOString().slice(0, 16) : '',
      min_age: v.min_age ? String(v.min_age) : '',
      max_age: v.max_age ? String(v.max_age) : '',
      min_experience: v.min_experience || '',
      preferred_qualifications: v.preferred_qualifications || '',
      working_hours: v.working_hours || '',
      salary_range: v.salary_range || '',
      additional_requirements: v.additional_requirements || '',
      publish_immediately: v.status === 'PUBLISHED',
    });
    setErrorMsg('');
    setModalOpen(true);
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setErrorMsg('');
    setSuccessMsg('');
    try {
      const payload = {
        job_title: form.job_title.trim(),
        openings_total: Number(form.openings_total),
        job_description: form.job_description.trim(),
        responsibilities: form.responsibilities.trim(),
        required_skills: form.required_skills.trim(),
        employment_type: form.employment_type,
        application_deadline: new Date(form.application_deadline).toISOString(),
        min_age: form.min_age ? Number(form.min_age) : null,
        max_age: form.max_age ? Number(form.max_age) : null,
        min_experience: form.min_experience.trim() || null,
        preferred_qualifications: form.preferred_qualifications.trim() || null,
        working_hours: form.working_hours.trim() || null,
        salary_range: form.salary_range.trim() || null,
        additional_requirements: form.additional_requirements.trim() || null,
      };

      if (editingId) {
        await api.patch(`/manager/vacancies/${editingId}`, payload);
        setSuccessMsg(`Vacancy '${payload.job_title}' updated.`);
      } else {
        payload.publish_immediately = Boolean(form.publish_immediately);
        await api.post('/manager/vacancies', payload);
        setSuccessMsg(`Vacancy '${payload.job_title}' created for ${currentStore?.name || 'your store'}.`);
      }
      setModalOpen(false);
      loadVacancies();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Failed to save vacancy.');
    } finally {
      setSaving(false);
    }
  };

  const handleStatusAction = async (v, action) => {
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.patch(`/manager/vacancies/${v.id}/status`, { action });
      setSuccessMsg(`Vacancy '${v.job_title}' updated (${action}).`);
      loadVacancies();
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || `Failed to ${action} vacancy.`);
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-2 border-b border-slate-200/60 dark:border-white/[0.06]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              Vacancy Management
            </h1>
            <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 font-bold uppercase">
              {currentStore?.code || 'STORE'}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Publish open Staff roles for {currentStore?.name || 'your store'}. Public applicants can only apply to active vacancies with remaining openings.
          </p>
        </div>
        <Button icon={Plus} onClick={openCreateModal}>
          Create Vacancy
        </Button>
      </div>

      {errorMsg && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}
      {successMsg && (
        <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-300">
          <Check className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {[
            { id: '', label: 'All' },
            { id: 'PUBLISHED', label: 'Published' },
            { id: 'DRAFT', label: 'Draft' },
            { id: 'PAUSED', label: 'Paused' },
            { id: 'CLOSED', label: 'Closed' },
          ].map((tab) => (
            <button
              key={tab.label}
              type="button"
              onClick={() => setStatusFilter(tab.id)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                statusFilter === tab.id
                  ? 'bg-emerald-600 text-white'
                  : 'bg-white dark:bg-obsidian-900 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-white/[0.08]'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadVacancies();
          }}
          className="flex gap-2"
        >
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search job title or ref..."
              className="pl-8 pr-3 py-1.5 text-xs bg-white dark:bg-obsidian-900 border border-slate-200 dark:border-white/[0.08] rounded-lg"
            />
          </div>
          <Button type="submit" variant="secondary" size="sm">Search</Button>
        </form>
      </div>

      {/* Vacancies Table */}
      <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl shadow-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px] tracking-wider border-b border-slate-200/80 dark:border-white/[0.06]">
              <tr>
                <th className="px-5 py-3">Position</th>
                <th className="px-5 py-3">Type</th>
                <th className="px-5 py-3">Openings</th>
                <th className="px-5 py-3">Verified Applicants</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Deadline</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
              {loading ? (
                <tr><td colSpan={7} className="px-5 py-10 text-center text-slate-400">Loading vacancies...</td></tr>
              ) : vacancies.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-slate-400">
                    <Briefcase className="w-6 h-6 mx-auto mb-2 opacity-40" />
                    No vacancies posted for your store yet. Click <strong>Create Vacancy</strong> to start hiring.
                  </td>
                </tr>
              ) : (
                vacancies.map((v) => {
                  const meta = STATUS_BADGE[v.effective_status] || STATUS_BADGE[v.status] || { variant: 'neutral', label: v.status };
                  return (
                    <tr key={v.id} className="hover:bg-slate-50/70 dark:hover:bg-white/[0.02]">
                      <td className="px-5 py-3.5">
                        <div className="font-semibold text-slate-900 dark:text-white">{v.job_title}</div>
                        <div className="font-mono text-[11px] text-slate-400">{v.reference_code}</div>
                      </td>
                      <td className="px-5 py-3.5">{v.employment_type}</td>
                      <td className="px-5 py-3.5 font-mono">
                        <span className="font-semibold text-slate-900 dark:text-white">{v.openings_remaining}</span>
                        <span className="text-slate-400"> / {v.openings_total} left</span>
                      </td>
                      <td className="px-5 py-3.5 font-mono">
                        <button
                          type="button"
                          onClick={() => navigate(`/manager/applications?vacancy_id=${v.id}`)}
                          className="text-emerald-600 dark:text-emerald-400 hover:underline font-semibold"
                        >
                          {v.verified_applicant_count} applicant{v.verified_applicant_count === 1 ? '' : 's'}
                        </button>
                      </td>
                      <td className="px-5 py-3.5">
                        <Badge variant={meta.variant} size="sm">{meta.label}</Badge>
                      </td>
                      <td className="px-5 py-3.5 font-mono text-[11px] text-slate-500">
                        {new Date(v.application_deadline).toLocaleDateString()}
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                          <Button
                            variant="ghost"
                            size="sm"
                            icon={Eye}
                            onClick={() => navigate(`/manager/applications?vacancy_id=${v.id}`)}
                          >
                            Applicants
                          </Button>
                          <Button variant="secondary" size="sm" icon={Edit2} onClick={() => openEditModal(v)}>
                            Edit
                          </Button>
                          {v.status === 'DRAFT' && (
                            <Button variant="primary" size="sm" icon={Send} onClick={() => handleStatusAction(v, 'publish')}>
                              Publish
                            </Button>
                          )}
                          {v.status === 'PUBLISHED' && (
                            <Button variant="outline" size="sm" icon={PauseCircle} onClick={() => handleStatusAction(v, 'pause')}>
                              Pause
                            </Button>
                          )}
                          {v.status === 'PAUSED' && (
                            <Button variant="primary" size="sm" icon={PlayCircle} onClick={() => handleStatusAction(v, 'resume')}>
                              Resume
                            </Button>
                          )}
                          {v.status !== 'CLOSED' && (
                            <Button variant="danger" size="sm" icon={XCircle} onClick={() => handleStatusAction(v, 'close')}>
                              Close
                            </Button>
                          )}
                          {v.status === 'CLOSED' && v.openings_remaining > 0 && (
                            <Button variant="outline" size="sm" icon={RefreshCw} onClick={() => handleStatusAction(v, 'reopen')}>
                              Reopen
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create / Edit Vacancy Modal */}
      <Modal
        isOpen={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? 'Edit Store Vacancy' : `Create Vacancy for ${currentStore?.name || 'Store'}`}
      >
        <form onSubmit={handleSave} className="space-y-3.5 text-xs max-h-[75vh] overflow-y-auto pr-1">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2">
              <label className="block font-medium mb-1">Job Title *</label>
              <input
                type="text"
                required
                value={form.job_title}
                onChange={(e) => setForm({ ...form, job_title: e.target.value })}
                placeholder="e.g. POS Cashier & Floor Associate"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Number of Open Positions *</label>
              <input
                type="number"
                required
                min={1}
                max={500}
                value={form.openings_total}
                onChange={(e) => setForm({ ...form, openings_total: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Employment Type *</label>
              <select
                value={form.employment_type}
                onChange={(e) => setForm({ ...form, employment_type: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              >
                {EMPLOYMENT_TYPES.map((t) => (
                  <option key={t} value={t}>{t}</option>
                ))}
              </select>
            </div>

            <div className="sm:col-span-2">
              <label className="block font-medium mb-1">Application Deadline *</label>
              <input
                type="datetime-local"
                required
                value={form.application_deadline}
                onChange={(e) => setForm({ ...form, application_deadline: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block font-medium mb-1">Job Description *</label>
              <textarea
                rows={3}
                required
                minLength={10}
                value={form.job_description}
                onChange={(e) => setForm({ ...form, job_description: e.target.value })}
                placeholder="Overview of the role and store environment..."
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block font-medium mb-1">Responsibilities *</label>
              <textarea
                rows={2}
                required
                minLength={5}
                value={form.responsibilities}
                onChange={(e) => setForm({ ...form, responsibilities: e.target.value })}
                placeholder="POS billing, FEFO shelf checks, customer support..."
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block font-medium mb-1">Required Skills *</label>
              <input
                type="text"
                required
                value={form.required_skills}
                onChange={(e) => setForm({ ...form, required_skills: e.target.value })}
                placeholder="Barcode scanning, accuracy, teamwork..."
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Minimum Age (optional)</label>
              <input
                type="number"
                min={16}
                max={90}
                value={form.min_age}
                onChange={(e) => setForm({ ...form, min_age: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium mb-1">Maximum Age (optional)</label>
              <input
                type="number"
                min={16}
                max={100}
                value={form.max_age}
                onChange={(e) => setForm({ ...form, max_age: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Minimum Experience</label>
              <input
                type="text"
                value={form.min_experience}
                onChange={(e) => setForm({ ...form, min_experience: e.target.value })}
                placeholder="e.g. 1 year retail"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium mb-1">Salary Range</label>
              <input
                type="text"
                value={form.salary_range}
                onChange={(e) => setForm({ ...form, salary_range: e.target.value })}
                placeholder="e.g. $16–$20 / hr"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div>
              <label className="block font-medium mb-1">Working Hours</label>
              <input
                type="text"
                value={form.working_hours}
                onChange={(e) => setForm({ ...form, working_hours: e.target.value })}
                placeholder="e.g. 9:00 AM – 5:00 PM"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>
            <div>
              <label className="block font-medium mb-1">Preferred Qualifications</label>
              <input
                type="text"
                value={form.preferred_qualifications}
                onChange={(e) => setForm({ ...form, preferred_qualifications: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block font-medium mb-1">Additional Requirements</label>
              <textarea
                rows={2}
                value={form.additional_requirements}
                onChange={(e) => setForm({ ...form, additional_requirements: e.target.value })}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              />
            </div>

            {!editingId && (
              <label className="sm:col-span-2 flex items-center gap-2 cursor-pointer p-2.5 rounded-lg bg-emerald-50/70 dark:bg-emerald-950/30 border border-emerald-200/70">
                <input
                  type="checkbox"
                  checked={form.publish_immediately}
                  onChange={(e) => setForm({ ...form, publish_immediately: e.target.checked })}
                />
                <span>Publish vacancy immediately on the public Staff Vacancies page</span>
              </label>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="ghost" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit" variant="primary" loading={saving}>
              {editingId ? 'Save Changes' : 'Create Vacancy'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
