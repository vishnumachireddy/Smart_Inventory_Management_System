import React, { useState, useRef, useEffect } from 'react';
import {
  Sparkles,
  X,
  Send,
  ShieldCheck,
  RotateCcw,
  ExternalLink,
  ChevronDown,
  Maximize2,
} from 'lucide-react';
import api from '../services/api';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getPortalPrefix, getUserRole } from '../utils/portal';
import { MarkdownBlock } from './ai/AssistantRichContent';

const ROLE_PROMPTS = {
  staff: [
    { label: 'Low Stock', q: 'Which products are low or out of stock right now?' },
    { label: 'Expiring FEFO', q: 'Show batches expiring within 7, 15, and 30 days' },
    { label: 'Shift Sales', q: "Show today's sales and top-selling items" },
  ],
  manager: [
    { label: 'Daily Briefing', q: "Give me today's Daily AI Operations Briefing" },
    { label: 'Low Stock', q: 'Which products are low or out of stock?' },
    { label: 'Reorder Plan', q: 'What should I reorder today without duplicating pending POs?' },
    { label: 'Expiring 30d', q: 'Show batches expiring within 7, 15, and 30 days' },
  ],
  platform_admin: [
    { label: 'Global Briefing', q: 'Give me a global store health comparison across all registered stores' },
    { label: 'Onboarding Queue', q: 'What is the status of pending store onboarding applications?' },
  ],
};

export const FloatingAssistant = () => {
  const { user } = useAuth();
  const role = getUserRole(user) || 'staff';
  const portalPrefix = getPortalPrefix(role);
  const quickPrompts = ROLE_PROMPTS[role] || ROLE_PROMPTS.staff;

  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: "Hello! I am your **StockSense AI Copilot**.\n\nI run grounded analytical queries directly on your authorized StockSense data.",
      suggested_actions: quickPrompts.slice(0, 3).map((p) => ({ label: p.label, query: p.q })),
    },
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef(null);
  const navigate = useNavigate();
  const location = useLocation();

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (isOpen) {
      scrollToBottom();
    }
  }, [messages, isOpen]);

  useEffect(() => {
    const handleOpen = () => setIsOpen(true);
    window.addEventListener('open-ai-assistant', handleOpen);
    return () => window.removeEventListener('open-ai-assistant', handleOpen);
  }, []);

  const handleSend = async (queryText) => {
    const textToSend = queryText || inputQuery;
    if (!textToSend.trim() || loading) return;

    const userMessage = { role: 'user', text: textToSend };
    setMessages((prev) => [...prev, userMessage]);
    setInputQuery('');
    setLoading(true);

    try {
      const res = await api.post('/ai/assistant/chat', { question: textToSend });
      const botResponse = {
        role: 'assistant',
        text: res.data.answer,
        suggested_actions: res.data.suggested_actions,
      };
      setMessages((prev) => [...prev, botResponse]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: err.response?.data?.detail || 'Sorry, unable to query authorized telemetry right now.',
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleClearHistory = () => {
    setMessages([
      {
        role: 'assistant',
        text: 'Conversation refreshed. How can I assist right now?',
        suggested_actions: quickPrompts.slice(0, 3).map((p) => ({ label: p.label, query: p.q })),
      },
    ]);
  };

  if (location.pathname.endsWith('/ai-assistant') || location.pathname.endsWith('/copilot')) {
    return null;
  }

  return (
    <>
      <div className="fixed bottom-6 right-6 z-40">
        <button
          onClick={() => setIsOpen((prev) => !prev)}
          className={`group relative flex items-center justify-center p-3.5 rounded-full shadow-xl transition-all duration-300 ${
            isOpen
              ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 scale-95'
              : 'bg-gradient-to-r from-emerald-500 via-teal-600 to-cyan-600 hover:from-emerald-600 hover:to-cyan-700 text-white hover:scale-105 shadow-emerald-500/25 ring-2 ring-emerald-400/40'
          }`}
          aria-label="Toggle StockSense AI Assistant"
        >
          {isOpen ? (
            <X className="w-6 h-6" />
          ) : (
            <div className="flex items-center gap-2 px-1">
              <Sparkles className="w-5 h-5 transition-transform group-hover:rotate-12" />
              <span className="text-xs font-semibold tracking-tight pr-1 hidden sm:inline">Ask AI</span>
            </div>
          )}
        </button>
      </div>

      {isOpen && (
        <div className="fixed bottom-22 right-4 sm:right-6 w-[94vw] sm:w-[440px] max-h-[82vh] h-[640px] bg-white dark:bg-obsidian-900 border border-slate-200/90 dark:border-white/[0.12] rounded-2xl shadow-2xl z-50 flex flex-col overflow-hidden font-sans">
          <div className="px-4 py-3.5 border-b border-slate-100 dark:border-white/[0.08] bg-slate-50/70 dark:bg-obsidian-850/80 backdrop-blur-sm flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-700 text-white flex items-center justify-center shadow-sm">
                <Sparkles className="w-4 h-4 text-emerald-100" />
              </div>
              <div>
                <h3 className="text-xs font-bold text-slate-900 dark:text-white flex items-center gap-1.5">
                  AI Inventory Copilot
                  <span className="inline-flex items-center gap-1 text-[9px] font-mono px-1.5 py-0.2 rounded bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20">
                    <ShieldCheck className="w-2.5 h-2.5" /> Grounded
                  </span>
                </h3>
                <p className="text-[10px] text-slate-400 font-mono uppercase">{role} scope</p>
              </div>
            </div>

            <div className="flex items-center gap-1">
              <button
                onClick={() => {
                  setIsOpen(false);
                  navigate(`${portalPrefix}/ai-assistant`);
                }}
                title="Open Full AI Workspace"
                className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 dark:hover:text-emerald-400 hover:bg-slate-200/50 dark:hover:bg-white/[0.06] transition"
              >
                <Maximize2 className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={handleClearHistory}
                title="Restart conversation"
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-200/50 dark:hover:bg-white/[0.06] transition"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setIsOpen(false)}
                title="Close drawer"
                className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 hover:bg-slate-200/50 dark:hover:bg-white/[0.06] transition"
              >
                <ChevronDown className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-4 text-xs">
            {messages.map((m, idx) => (
              <div key={idx} className={`flex gap-2.5 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                {m.role === 'assistant' && (
                  <div className="w-6 h-6 rounded-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 flex items-center justify-center shrink-0 font-mono text-[9px] font-bold mt-0.5">
                    SS
                  </div>
                )}
                <div
                  className={`p-3 rounded-xl max-w-[85%] leading-relaxed ${
                    m.role === 'user'
                      ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 font-medium rounded-tr-none shadow-sm'
                      : 'bg-slate-100/90 dark:bg-obsidian-800 border border-slate-200/80 dark:border-white/[0.06] text-slate-800 dark:text-slate-200 rounded-tl-none'
                  }`}
                >
                  {m.role === 'assistant' ? <MarkdownBlock content={m.text} /> : m.text}

                  {m.suggested_actions && m.suggested_actions.length > 0 && (
                    <div className="mt-2.5 pt-2 border-t border-slate-200/60 dark:border-white/[0.06] flex flex-wrap gap-1.5">
                      {m.suggested_actions.map((act, i) => (
                        <button
                          key={i}
                          onClick={() => {
                            if (act.query) {
                              handleSend(act.query);
                            } else if (act.path) {
                              const mapped =
                                act.path === '/ai-insights'
                                  ? `${portalPrefix}/forecasting`
                                  : act.path === '/'
                                  ? `${portalPrefix}/dashboard`
                                  : `${portalPrefix}${act.path}`;
                              navigate(mapped);
                              setIsOpen(false);
                            }
                          }}
                          className="px-2 py-1 rounded bg-white dark:bg-obsidian-900 hover:bg-slate-200/70 dark:hover:bg-obsidian-800 border border-slate-200/80 dark:border-white/[0.08] text-[10px] font-medium text-slate-700 dark:text-slate-300 transition flex items-center gap-1 shadow-2xs"
                        >
                          {act.label}
                          {act.path && <ExternalLink className="w-2.5 h-2.5 opacity-60" />}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ))}

            {loading && (
              <div className="flex gap-2.5 items-center text-slate-400 text-xs">
                <div className="w-6 h-6 rounded-md bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border border-emerald-500/20 flex items-center justify-center shrink-0 font-mono text-[9px] font-bold">
                  SS
                </div>
                <span className="text-[11px] font-mono text-slate-400">Analyzing verified database telemetry...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="px-4 py-1.5 bg-slate-50 dark:bg-obsidian-950/60 border-t border-slate-100 dark:border-white/[0.06] flex items-center gap-1.5 overflow-x-auto no-scrollbar">
            <span className="text-[9px] font-mono text-slate-400 shrink-0 uppercase tracking-wider">Quick:</span>
            {quickPrompts.map((btn, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(btn.q)}
                className="shrink-0 px-2 py-0.5 rounded-full text-[10px] font-medium bg-slate-200/60 dark:bg-white/[0.06] hover:bg-slate-300/80 dark:hover:bg-white/[0.12] text-slate-600 dark:text-slate-300 transition"
              >
                {btn.label}
              </button>
            ))}
          </div>

          <div className="p-3 border-t border-slate-100 dark:border-white/[0.06] bg-white dark:bg-obsidian-900">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="flex items-center gap-2"
            >
              <input
                type="text"
                value={inputQuery}
                onChange={(e) => setInputQuery(e.target.value)}
                placeholder="Ask AI about authorized telemetry..."
                className="flex-1 px-3.5 py-2 text-xs rounded-xl bg-slate-50 dark:bg-obsidian-800 border border-slate-200/80 dark:border-white/[0.08] focus:outline-none focus:ring-1 focus:ring-emerald-500 dark:focus:ring-emerald-400 text-slate-900 dark:text-white placeholder-slate-400"
              />
              <button
                type="submit"
                disabled={!inputQuery.trim() || loading}
                className="p-2 rounded-xl bg-slate-900 dark:bg-white text-white dark:text-obsidian-950 hover:bg-slate-800 dark:hover:bg-slate-100 disabled:opacity-40 disabled:cursor-not-allowed transition"
              >
                <Send className="w-3.5 h-3.5" />
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
};
