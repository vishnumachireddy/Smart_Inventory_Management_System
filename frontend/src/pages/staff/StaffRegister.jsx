import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Briefcase,
  Calendar,
  ClipboardCheck,
  Clock,
  DollarSign,
  FilterX,
  MapPin,
  Search,
  Store as StoreIcon,
  Users,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { StockSenseLogo } from '../../components/common/StockSenseLogo';

const EMPLOYMENT_TYPES = ['Full-time', 'Part-time', 'Temporary', 'Contract'];

export const StaffRegister = () => {
  const navigate = useNavigate();
  const [vacancies, setVacancies] = useState([]);
  const [locations, setLocations] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  const [search, setSearch] = useState('');
  const [locationFilter, setLocationFilter] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [sort, setSort] = useState('newest');
  const [page, setPage] = useState(1);
  const pageSize = 9;

  const loadVacancies = async (overrideParams) => {
    setLoading(true);
    setErrorMsg('');
    try {
      const qSearch = overrideParams?.search !== undefined ? overrideParams.search : search;
      const qLoc = overrideParams?.location !== undefined ? overrideParams.location : locationFilter;
      const qType = overrideParams?.type !== undefined ? overrideParams.type : typeFilter;
      const qSort = overrideParams?.sort !== undefined ? overrideParams.sort : sort;
      const qPage = overrideParams?.page !== undefined ? overrideParams.page : page;

      const params = { sort: qSort, page: qPage, page_size: pageSize };
      if (qSearch.trim()) params.search = qSearch.trim();
      if (qLoc) params.location = qLoc;
      if (qType) params.employment_type = qType;

      const res = await api.get('/vacancies', { params });
      setVacancies(res.data?.items || []);
      setLocations(res.data?.locations || []);
      setTotal(res.data?.total || 0);
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Unable to load open staff vacancies right now. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadVacancies();
  }, [locationFilter, typeFilter, sort, page]);

  const handleClearFilters = () => {
    setSearch('');
    setLocationFilter('');
    setTypeFilter('');
    setSort('newest');
    setPage(1);
    loadVacancies({ search: '', location: '', type: '', sort: 'newest', page: 1 });
  };

  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const hasFilters = Boolean(search.trim() || locationFilter || typeFilter || sort !== 'newest');

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-obsidian-950 text-slate-900 dark:text-slate-100 font-sans">
      {/* Header */}
      <header className="bg-white dark:bg-obsidian-900 border-b border-slate-200/80 dark:border-white/[0.08]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
          <StockSenseLogo to="/landing" subtitle="Store Careers & Staff Hiring" />
          <div className="flex items-center gap-3 text-xs">
            <Link
              to="/staff/application-status"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 dark:border-white/[0.1] text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-white/[0.04] font-medium transition"
            >
              <ClipboardCheck className="w-3.5 h-3.5 text-blue-500" />
              <span>Track Application</span>
            </Link>
            <Link
              to="/staff/login"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-900 dark:bg-white text-white dark:text-obsidian-950 font-semibold transition"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Staff Login</span>
            </Link>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
        {/* Hero Header */}
        <div className="bg-obsidian-900 text-white rounded-2xl p-6 sm:p-8 border border-white/[0.08] relative overflow-hidden">
          <div className="absolute inset-0 bg-grid-pattern opacity-20 pointer-events-none" />
          <div className="relative z-10 max-w-2xl">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-mono font-semibold bg-blue-500/15 text-blue-300 border border-blue-500/30 mb-3">
              VERIFIED STORE OPENINGS
            </span>
            <h1 className="text-2xl sm:text-3xl font-bold tracking-tight">
              Open Store Staff Positions
            </h1>
            <p className="text-sm text-slate-300 mt-2 leading-relaxed">
              Apply directly to an active vacancy published by a StockSense Store Manager. Verified applications are reviewed by the hiring store, and accepted candidates receive a secure single-use account activation link.
            </p>
          </div>
        </div>

        {/* Search & Filter Bar */}
        <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl p-4 shadow-subtle">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-3 items-center">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                setPage(1);
                loadVacancies({ page: 1 });
              }}
              className="lg:col-span-4 flex gap-2"
            >
              <div className="relative flex-1">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  aria-label="Search by job title"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search job title, skills, or store..."
                  className="w-full pl-9 pr-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
                />
              </div>
              <Button type="submit" variant="primary" size="sm">
                Search
              </Button>
            </form>

            <div className="lg:col-span-3">
              <select
                aria-label="Filter by store location"
                value={locationFilter}
                onChange={(e) => {
                  setLocationFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              >
                <option value="">All Store Locations</option>
                {locations.map((loc) => (
                  <option key={loc} value={loc}>
                    {loc}
                  </option>
                ))}
              </select>
            </div>

            <div className="lg:col-span-2">
              <select
                aria-label="Filter by employment type"
                value={typeFilter}
                onChange={(e) => {
                  setTypeFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              >
                <option value="">All Types</option>
                {EMPLOYMENT_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            <div className="lg:col-span-2">
              <select
                aria-label="Sort vacancies"
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-lg"
              >
                <option value="newest">Sort: Newest</option>
                <option value="deadline">Closing Soonest</option>
              </select>
            </div>

            <div className="lg:col-span-1 flex justify-end">
              {hasFilters && (
                <Button variant="ghost" size="sm" icon={FilterX} onClick={handleClearFilters}>
                  Clear
                </Button>
              )}
            </div>
          </div>
        </div>

        {/* Error State */}
        {errorMsg && (
          <div className="p-4 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex flex-wrap items-center justify-between gap-3 text-xs text-rose-700 dark:text-rose-300">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
            <Button variant="outline" size="sm" onClick={() => loadVacancies()}>
              Retry
            </Button>
          </div>
        )}

        {/* Vacancies Grid */}
        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {[1, 2, 3].map((n) => (
              <div
                key={n}
                className="h-64 rounded-2xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] animate-pulse"
              />
            ))}
          </div>
        ) : vacancies.length === 0 ? (
          <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-12 text-center space-y-3">
            <Briefcase className="w-9 h-9 text-slate-300 dark:text-slate-600 mx-auto" />
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">
              No staff vacancies are currently available. Please check again later.
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
              Staff applications open whenever a Store Manager publishes an active vacancy. If you already applied, you can check your status anytime.
            </p>
            {hasFilters && (
              <Button variant="outline" size="sm" onClick={handleClearFilters}>
                Clear Search &amp; Filters
              </Button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {vacancies.map((v) => (
              <article
                key={v.id}
                className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-4 border-t-blue-500 rounded-2xl p-5 shadow-card flex flex-col justify-between gap-4 hover:shadow-lg transition"
              >
                <div className="space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <Badge variant="info" size="sm">
                      {v.employment_type}
                    </Badge>
                    <Badge variant="success" size="sm">
                      {v.openings_remaining} opening{v.openings_remaining === 1 ? '' : 's'}
                    </Badge>
                  </div>

                  <div>
                    <h2 className="text-lg font-bold text-slate-900 dark:text-white leading-snug">
                      {v.job_title}
                    </h2>
                    <div className="flex items-center gap-1.5 text-xs font-medium text-emerald-700 dark:text-emerald-400 mt-1">
                      <StoreIcon className="w-3.5 h-3.5 shrink-0" />
                      <span>{v.store_name}</span>
                    </div>
                    <div className="flex items-start gap-1.5 text-[11px] text-slate-500 dark:text-slate-400 mt-1">
                      <MapPin className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      <span>{v.store_location}</span>
                    </div>
                  </div>

                  <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed line-clamp-3">
                    {v.short_description}
                  </p>

                  <div className="pt-2 border-t border-slate-100 dark:border-white/[0.06] space-y-1.5 text-[11px] text-slate-600 dark:text-slate-400">
                    <div>
                      <span className="font-semibold text-slate-700 dark:text-slate-200">Required skills:</span>{' '}
                      {v.required_skills}
                    </div>
                    {v.min_experience && (
                      <div className="flex items-center gap-1.5">
                        <Users className="w-3.5 h-3.5 text-slate-400" />
                        <span>Experience: {v.min_experience}</span>
                      </div>
                    )}
                    {v.salary_range && (
                      <div className="flex items-center gap-1.5">
                        <DollarSign className="w-3.5 h-3.5 text-slate-400" />
                        <span>{v.salary_range}</span>
                      </div>
                    )}
                    {v.working_hours && (
                      <div className="flex items-center gap-1.5">
                        <Clock className="w-3.5 h-3.5 text-slate-400" />
                        <span>{v.working_hours}</span>
                      </div>
                    )}
                    <div className="flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      <span>Apply by {new Date(v.application_deadline).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>

                <Button
                  variant="primary"
                  className="w-full justify-center"
                  onClick={() => navigate(`/staff/apply/${v.id}`)}
                >
                  <span>Apply Now</span>
                  <ArrowRight className="w-4 h-4 ml-1.5" />
                </Button>
              </article>
            ))}
          </div>
        )}

        {/* Pagination */}
        {total > pageSize && (
          <div className="flex items-center justify-between text-xs text-slate-500 pt-2">
            <span>
              Showing page {page} of {totalPages} ({total} open position{total === 1 ? '' : 's'})
            </span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                Previous
              </Button>
              <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                Next
              </Button>
            </div>
          </div>
        )}
      </main>
    </div>
  );
};
