import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  ClipboardCheck,
  Clock,
  DollarSign,
  FileUp,
  KeyRound,
  Mail,
  MapPin,
  Phone,
  RefreshCw,
  ShieldCheck,
  Store as StoreIcon,
  User,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../../components/common/UIComponents';
import { StockSenseLogo } from '../../components/common/StockSenseLogo';

export const StaffVacancyApply = () => {
  const { vacancyId } = useParams();
  const navigate = useNavigate();

  const [vacancy, setVacancy] = useState(null);
  const [loadingVacancy, setLoadingVacancy] = useState(true);
  const [vacancyErr, setVacancyErr] = useState('');

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    age: '',
    employee_id: '',
    previous_experience: '',
    skills: '',
    additional_info: '',
    website: '', // honeypot
  });
  const [resumeFile, setResumeFile] = useState(null);

  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [submitted, setSubmitted] = useState(null);

  // OTP Verification Step
  const [otp, setOtp] = useState('');
  const [verifying, setVerifying] = useState(false);
  const [verified, setVerified] = useState(null);
  const [cooldownSec, setCooldownSec] = useState(0);
  const [resending, setResending] = useState(false);
  const [infoMsg, setInfoMsg] = useState('');

  useEffect(() => {
    const fetchVacancy = async () => {
      setLoadingVacancy(true);
      setVacancyErr('');
      try {
        const res = await api.get(`/vacancies/${vacancyId}`);
        setVacancy(res.data);
      } catch (err) {
        setVacancyErr(err.response?.data?.detail || 'This vacancy is unavailable or no longer accepting applications.');
      } finally {
        setLoadingVacancy(false);
      }
    };
    fetchVacancy();
  }, [vacancyId]);

  useEffect(() => {
    if (cooldownSec <= 0) return;
    const t = setInterval(() => setCooldownSec((s) => (s > 1 ? s - 1 : 0)), 1000);
    return () => clearInterval(t);
  }, [cooldownSec]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setInfoMsg('');

    const ageNum = Number(form.age);
    if (!Number.isInteger(ageNum) || ageNum < 16 || ageNum > 100) {
      setErrorMsg('Please enter a valid age between 16 and 100.');
      return;
    }
    if (vacancy?.min_age && ageNum < vacancy.min_age) {
      setErrorMsg(`Minimum age requirement for this role is ${vacancy.min_age}.`);
      return;
    }
    if (vacancy?.max_age && ageNum > vacancy.max_age) {
      setErrorMsg(`Maximum age limit for this role is ${vacancy.max_age}.`);
      return;
    }

    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append('full_name', form.full_name.trim());
      fd.append('email', form.email.trim().toLowerCase());
      fd.append('phone', form.phone.trim());
      fd.append('age', String(ageNum));
      if (form.employee_id.trim()) fd.append('employee_id', form.employee_id.trim());
      if (form.previous_experience.trim()) fd.append('previous_experience', form.previous_experience.trim());
      if (form.skills.trim()) fd.append('skills', form.skills.trim());
      if (form.additional_info.trim()) fd.append('additional_info', form.additional_info.trim());
      if (form.website) fd.append('website', form.website);
      if (resumeFile) fd.append('resume', resumeFile);

      const res = await api.post(`/vacancies/${vacancyId}/apply`, fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setSubmitted(res.data);
      setCooldownSec(60);
      if (res.data?.status_token) {
        sessionStorage.setItem('stocksense_staff_status_token', res.data.status_token);
      }
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Application submission failed.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    if (otp.trim().length !== 6) {
      setErrorMsg('Enter the 6-digit OTP code sent to your email.');
      return;
    }
    setVerifying(true);
    try {
      const res = await api.post('/vacancy-applications/verify-email', {
        email: form.email.trim().toLowerCase(),
        otp: otp.trim(),
        application_reference: submitted?.reference_code || undefined,
      });
      setVerified(res.data);
      if (res.data?.status_token) {
        sessionStorage.setItem('stocksense_staff_status_token', res.data.status_token);
      }
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Invalid or expired OTP code.');
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async () => {
    if (cooldownSec > 0) return;
    setErrorMsg('');
    setInfoMsg('');
    setResending(true);
    try {
      const res = await api.post('/vacancy-applications/resend-verification', {
        email: form.email.trim().toLowerCase(),
        application_reference: submitted?.reference_code || undefined,
      });
      setCooldownSec(60);
      setInfoMsg(res.data?.message || 'A fresh verification OTP was sent.');
    } catch (err) {
      setErrorMsg(err.response?.data?.detail || 'Unable to resend verification right now.');
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-obsidian-950 font-sans">
      <header className="bg-white dark:bg-obsidian-900 border-b border-slate-200/80 dark:border-white/[0.08]">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <StockSenseLogo to="/landing" subtitle="Vacancy Application" />
          <Link
            to="/staff/register"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300 hover:text-blue-600"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>All Open Vacancies</span>
          </Link>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
        {loadingVacancy ? (
          <div className="bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-12 text-center">
            <div className="w-7 h-7 border-3 border-blue-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
            <p className="text-xs font-mono text-slate-400">Loading vacancy specification...</p>
          </div>
        ) : vacancyErr ? (
          <div className="max-w-lg mx-auto bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-8 text-center space-y-4">
            <AlertCircle className="w-8 h-8 text-rose-500 mx-auto" />
            <h1 className="text-lg font-bold text-slate-900 dark:text-white">Vacancy Unavailable</h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">{vacancyErr}</p>
            <Button variant="primary" onClick={() => navigate('/staff/register')}>
              Browse Open Vacancies
            </Button>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Vacancy Overview (Read-only & store-locked) */}
            <section className="lg:col-span-5 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-2xl p-6 shadow-card space-y-5">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-2">
                  <Badge variant="info" size="sm">{vacancy.employment_type}</Badge>
                  <Badge variant="success" size="sm">{vacancy.openings_remaining} opening{vacancy.openings_remaining === 1 ? '' : 's'} left</Badge>
                </div>
                <h1 className="text-xl font-bold text-slate-900 dark:text-white">{vacancy.job_title}</h1>
                <div className="flex items-center gap-1.5 text-xs font-semibold text-emerald-700 dark:text-emerald-400 mt-1.5">
                  <StoreIcon className="w-4 h-4" />
                  <span>{vacancy.store_name} ({vacancy.store_code})</span>
                </div>
                <div className="flex items-start gap-1.5 text-xs text-slate-500 dark:text-slate-400 mt-1">
                  <MapPin className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                  <span>{vacancy.store_location}</span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5 text-xs p-3.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06]">
                <div>
                  <span className="text-[10px] font-mono text-slate-400 block">DEADLINE</span>
                  <span className="font-medium inline-flex items-center gap-1 mt-0.5">
                    <Calendar className="w-3.5 h-3.5 text-slate-400" />
                    {new Date(vacancy.application_deadline).toLocaleDateString()}
                  </span>
                </div>
                {vacancy.salary_range && (
                  <div>
                    <span className="text-[10px] font-mono text-slate-400 block">COMPENSATION</span>
                    <span className="font-medium inline-flex items-center gap-1 mt-0.5">
                      <DollarSign className="w-3.5 h-3.5 text-slate-400" />
                      {vacancy.salary_range}
                    </span>
                  </div>
                )}
                {vacancy.working_hours && (
                  <div>
                    <span className="text-[10px] font-mono text-slate-400 block">HOURS</span>
                    <span className="font-medium inline-flex items-center gap-1 mt-0.5">
                      <Clock className="w-3.5 h-3.5 text-slate-400" />
                      {vacancy.working_hours}
                    </span>
                  </div>
                )}
                {vacancy.min_experience && (
                  <div>
                    <span className="text-[10px] font-mono text-slate-400 block">EXPERIENCE</span>
                    <span className="font-medium block mt-0.5">{vacancy.min_experience}</span>
                  </div>
                )}
              </div>

              <div className="space-y-3 text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                <div>
                  <h2 className="font-bold text-slate-900 dark:text-white mb-1">Role Description</h2>
                  <p className="whitespace-pre-line">{vacancy.job_description}</p>
                </div>
                <div>
                  <h2 className="font-bold text-slate-900 dark:text-white mb-1">Key Responsibilities</h2>
                  <p className="whitespace-pre-line">{vacancy.responsibilities}</p>
                </div>
                <div>
                  <h2 className="font-bold text-slate-900 dark:text-white mb-1">Required Skills</h2>
                  <p>{vacancy.required_skills}</p>
                </div>
                {vacancy.preferred_qualifications && (
                  <div>
                    <h2 className="font-bold text-slate-900 dark:text-white mb-1">Preferred Qualifications</h2>
                    <p>{vacancy.preferred_qualifications}</p>
                  </div>
                )}
              </div>
            </section>

            {/* Right Application Form / Verification */}
            <section className="lg:col-span-7 bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] border-t-4 border-t-blue-500 rounded-2xl p-6 sm:p-8 shadow-card">
              {verified ? (
                <div className="py-6 text-center space-y-4">
                  <div className="w-12 h-12 rounded-xl bg-emerald-500/10 text-emerald-600 border border-emerald-500/25 flex items-center justify-center mx-auto">
                    <CheckCircle2 className="w-6 h-6" />
                  </div>
                  <Badge variant="success" size="sm">APPLICATION VERIFIED</Badge>
                  <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                    Sent to {verified.store_name} Manager
                  </h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                    {verified.message}
                  </p>
                  <div className="p-3 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/80 dark:border-white/[0.08] text-xs font-mono">
                    Reference: <strong>{verified.reference_code}</strong>
                  </div>
                  <div className="flex flex-wrap justify-center gap-2.5">
                    <Button
                      variant="primary"
                      onClick={() => navigate(`/staff/application-status?token=${encodeURIComponent(verified.status_token)}`)}
                    >
                      <ClipboardCheck className="w-4 h-4 mr-1.5" />
                      <span>Track Application Timeline</span>
                    </Button>
                    <Button variant="outline" onClick={() => navigate('/staff/register')}>
                      Browse More Vacancies
                    </Button>
                  </div>
                </div>
              ) : submitted ? (
                <div className="space-y-5">
                  <div>
                    <Badge variant="primary" size="sm">STEP 2 • VERIFY EMAIL ADDRESS</Badge>
                    <h2 className="text-xl font-bold text-slate-900 dark:text-white mt-2">
                      Confirm Your Email to Enter Review
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                      Enter the 6-digit OTP sent to <strong>{form.email}</strong> (or click the verification link in the email).
                    </p>
                  </div>

                  <div className="p-3.5 rounded-xl bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200/70 text-xs flex justify-between flex-wrap gap-2">
                    <span>Reference: <strong className="font-mono">{submitted.reference_code}</strong></span>
                    <span>Vacancy: <strong>{submitted.job_title}</strong></span>
                  </div>

                  {errorMsg && (
                    <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 text-xs text-rose-700 flex items-center gap-2">
                      <AlertCircle className="w-4 h-4 shrink-0" />
                      <span>{errorMsg}</span>
                    </div>
                  )}
                  {infoMsg && (
                    <div className="p-3 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 text-xs text-emerald-700">
                      {infoMsg}
                    </div>
                  )}

                  <form onSubmit={handleVerifyOtp} className="space-y-4">
                    <div>
                      <label htmlFor="app-otp" className="block text-xs font-medium mb-1">6-Digit OTP</label>
                      <div className="relative">
                        <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                        <input
                          id="app-otp"
                          type="text"
                          inputMode="numeric"
                          maxLength={6}
                          required
                          value={otp}
                          onChange={(e) => setOtp(e.target.value.replace(/\D/g, '').slice(0, 6))}
                          placeholder="000000"
                          className="w-full pl-10 pr-4 py-2.5 text-center text-lg font-mono tracking-[0.4em] bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                        />
                      </div>
                    </div>
                    <Button type="submit" variant="primary" className="w-full justify-center py-2.5" loading={verifying}>
                      <span>Verify Email &amp; Submit to Store Manager</span>
                      <ArrowRight className="w-4 h-4 ml-1.5" />
                    </Button>
                  </form>

                  <div className="flex items-center justify-between text-xs pt-3 border-t border-slate-100 dark:border-white/[0.06]">
                    <button
                      type="button"
                      onClick={handleResend}
                      disabled={cooldownSec > 0 || resending}
                      className="inline-flex items-center gap-1.5 text-blue-600 dark:text-blue-400 disabled:text-slate-400 font-medium"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${resending ? 'animate-spin' : ''}`} />
                      <span>{cooldownSec > 0 ? `Resend in ${cooldownSec}s` : 'Resend Verification Code'}</span>
                    </button>
                    <Link
                      to={`/staff/application-status?token=${encodeURIComponent(submitted.status_token || '')}`}
                      className="text-slate-500 underline"
                    >
                      Check status
                    </Link>
                  </div>
                </div>
              ) : (
                <>
                  <div className="mb-5">
                    <h2 className="text-xl font-bold text-slate-900 dark:text-white">
                      Candidate Application Form
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                      Applying for <strong>{vacancy.job_title}</strong> at <strong>{vacancy.store_name}</strong>. Store assignment is bound automatically to this vacancy.
                    </p>
                  </div>

                  {errorMsg && (
                    <div className="mb-4 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-start gap-2 text-xs text-rose-700 dark:text-rose-300">
                      <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                      <span>{errorMsg}</span>
                    </div>
                  )}

                  <form onSubmit={handleSubmit} className="space-y-4">
                    <div className="sr-only" aria-hidden="true">
                      <label htmlFor="app-website">Website</label>
                      <input
                        id="app-website"
                        type="text"
                        tabIndex={-1}
                        autoComplete="off"
                        value={form.website}
                        onChange={(e) => setForm({ ...form, website: e.target.value })}
                      />
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <div className="sm:col-span-2">
                        <label htmlFor="app-fullname" className="block text-xs font-medium mb-1">
                          Full Name <span className="text-rose-500">*</span>
                        </label>
                        <div className="relative">
                          <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                          <input
                            id="app-fullname"
                            type="text"
                            required
                            value={form.full_name}
                            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                            placeholder="Your full legal name"
                            className="w-full pl-10 pr-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                          />
                        </div>
                      </div>

                      <div>
                        <label htmlFor="app-email" className="block text-xs font-medium mb-1">
                          Email Address <span className="text-rose-500">*</span>
                        </label>
                        <div className="relative">
                          <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                          <input
                            id="app-email"
                            type="email"
                            required
                            value={form.email}
                            onChange={(e) => setForm({ ...form, email: e.target.value })}
                            placeholder="candidate@example.com"
                            className="w-full pl-10 pr-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                          />
                        </div>
                      </div>

                      <div>
                        <label htmlFor="app-phone" className="block text-xs font-medium mb-1">
                          Phone Number <span className="text-rose-500">*</span>
                        </label>
                        <div className="relative">
                          <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                          <input
                            id="app-phone"
                            type="tel"
                            required
                            value={form.phone}
                            onChange={(e) => setForm({ ...form, phone: e.target.value })}
                            placeholder="+1 555 234 5678"
                            className="w-full pl-10 pr-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                          />
                        </div>
                      </div>

                      <div>
                        <label htmlFor="app-age" className="block text-xs font-medium mb-1">
                          Age <span className="text-rose-500">*</span>
                        </label>
                        <input
                          id="app-age"
                          type="number"
                          required
                          min={vacancy.min_age || 16}
                          max={vacancy.max_age || 100}
                          value={form.age}
                          onChange={(e) => setForm({ ...form, age: e.target.value })}
                          placeholder="18+"
                          className="w-full px-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                        />
                      </div>

                      <div>
                        <label htmlFor="app-empid" className="block text-xs font-medium mb-1">
                          Employee ID <span className="text-slate-400 font-normal">(if already assigned)</span>
                        </label>
                        <input
                          id="app-empid"
                          type="text"
                          value={form.employee_id}
                          onChange={(e) => setForm({ ...form, employee_id: e.target.value })}
                          placeholder="Optional"
                          className="w-full px-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                        />
                      </div>

                      <div className="sm:col-span-2">
                        <label htmlFor="app-skills" className="block text-xs font-medium mb-1">
                          Relevant Skills <span className="text-slate-400 font-normal">(optional)</span>
                        </label>
                        <input
                          id="app-skills"
                          type="text"
                          value={form.skills}
                          onChange={(e) => setForm({ ...form, skills: e.target.value })}
                          placeholder="POS checkout, inventory replenishment, FEFO rotation..."
                          className="w-full px-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                        />
                      </div>

                      <div className="sm:col-span-2">
                        <label htmlFor="app-exp" className="block text-xs font-medium mb-1">
                          Previous Experience <span className="text-slate-400 font-normal">(optional)</span>
                        </label>
                        <textarea
                          id="app-exp"
                          rows={2}
                          value={form.previous_experience}
                          onChange={(e) => setForm({ ...form, previous_experience: e.target.value })}
                          placeholder="Summarize relevant retail, warehouse, or cashier experience..."
                          className="w-full px-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                        />
                      </div>

                      <div className="sm:col-span-2">
                        <label htmlFor="app-resume" className="block text-xs font-medium mb-1">
                          Resume Upload <span className="text-slate-400 font-normal">(optional • PDF, DOC, DOCX, TXT up to 2 MB)</span>
                        </label>
                        <label className="flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-dashed border-slate-300 dark:border-white/[0.15] cursor-pointer text-xs text-slate-600 dark:text-slate-300">
                          <FileUp className="w-4 h-4 text-blue-500 shrink-0" />
                          <span className="truncate">{resumeFile ? resumeFile.name : 'Choose a resume file (optional)...'}</span>
                          <input
                            id="app-resume"
                            type="file"
                            accept=".pdf,.doc,.docx,.txt"
                            className="sr-only"
                            onChange={(e) => setResumeFile(e.target.files?.[0] || null)}
                          />
                        </label>
                      </div>

                      <div className="sm:col-span-2">
                        <label htmlFor="app-notes" className="block text-xs font-medium mb-1">
                          Additional Information <span className="text-slate-400 font-normal">(optional)</span>
                        </label>
                        <textarea
                          id="app-notes"
                          rows={2}
                          value={form.additional_info}
                          onChange={(e) => setForm({ ...form, additional_info: e.target.value })}
                          placeholder="Availability, preferred shifts, or notes for the Store Manager..."
                          className="w-full px-3.5 py-2.5 text-sm bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] rounded-xl"
                        />
                      </div>
                    </div>

                    <div className="p-3 rounded-xl bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06] flex items-start gap-2.5 text-[11px] text-slate-500 dark:text-slate-400">
                      <ShieldCheck className="w-4 h-4 text-blue-500 shrink-0 mt-0.5" />
                      <span>
                        No password is requested now. If accepted by the Store Manager, you will receive an activation email to set your own password.
                      </span>
                    </div>

                    <Button type="submit" variant="primary" className="w-full justify-center py-2.5" loading={submitting}>
                      <span>Submit Application &amp; Send Verification OTP</span>
                      <ArrowRight className="w-4 h-4 ml-1.5" />
                    </Button>
                  </form>
                </>
              )}
            </section>
          </div>
        )}
      </main>
    </div>
  );
};
