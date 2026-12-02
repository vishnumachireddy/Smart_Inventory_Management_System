import React, { useState, useEffect, useRef } from 'react';
import {
  Send,
  ArrowRight,
  ShieldCheck,
  Sliders,
  Sparkles,
  MessageSquarePlus,
  Trash2,
  FileText,
  RefreshCw,
  AlertCircle,
  MessageSquare,
} from 'lucide-react';
import api, { API_BASE_URL } from '../services/api';
import { Card, Badge, Button } from '../components/common/UIComponents';
import { AssistantRichContent } from '../components/ai/AssistantRichContent';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { getPortalPrefix, getUserRole } from '../utils/portal';

const mapAssistantPath = (rawPath, prefix) => {
  if (!rawPath) return prefix;
  if (rawPath === '/ai-insights') return `${prefix}/forecasting`;
  if (rawPath === '/ai-assistant') return `${prefix}/ai-assistant`;
  if (rawPath === '/') return `${prefix}/dashboard`;
  return `${prefix}${rawPath}`;
};

const buildWelcomeMessage = (role, config) => {
  const suggestions = (config?.suggested_questions || []).map((q) => ({ label: q, query: q }));
  const storeName = config?.store?.name;
  const intro =
    role === 'platform_admin'
      ? 'Welcome to **StockSense Platform AI Intelligence**. Ask for cross-store health comparisons, store risk audits, or onboarding pipeline insights.'
      : role === 'manager'
      ? `Welcome to **StockSense AI Inventory Copilot** for **${storeName || 'your store'}**. Ask about low/excess stock, expiry risk (7/15/30d), ML demand forecasts, deduplicated reorders, sales trends, or supplier delivery history.`
      : `Welcome to **StockSense Staff AI Assistant** for **${storeName || 'your store'}**. Ask about product availability, near-expiry FEFO shelf priority, or today's shift sales.`;

  return {
    role: 'assistant',
    text: intro,
    suggested_actions: suggestions,
  };
};

export const AIAssistant = () => {
  const { user, currentStore } = useAuth();
  const role = getUserRole(user) || 'staff';
  const portalPrefix = getPortalPrefix(role);
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState('copilot'); // 'copilot' | 'simulator'
  const [config, setConfig] = useState(null);
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [selectedPlatformStoreId, setSelectedPlatformStoreId] = useState('');

  const [messages, setMessages] = useState([]);
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [errorBanner, setErrorBanner] = useState('');

  // Manager Decision Simulator State
  const [recs, setRecs] = useState([]);
  const [selectedProductId, setSelectedProductId] = useState('');
  const [orderQtyInput, setOrderQtyInput] = useState(50);
  const [simDiscountPct, setSimDiscountPct] = useState(0);

  const threadEndRef = useRef(null);

  const scrollToBottom = () => {
    threadEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading]);

  const loadConfigAndHistory = async () => {
    try {
      const [cfgRes, convRes] = await Promise.all([
        api.get('/ai/assistant/config'),
        api.get('/ai/assistant/conversations'),
      ]);
      const cfg = cfgRes.data;
      setConfig(cfg);
      setConversations(convRes.data || []);
      if (messages.length === 0) {
        setMessages([buildWelcomeMessage(role, cfg)]);
      }
    } catch (err) {
      setErrorBanner(err.response?.data?.detail || 'Unable to initialize AI Assistant configuration.');
    }
  };

  useEffect(() => {
    loadConfigAndHistory();
  }, [role, currentStore?.id]);

  useEffect(() => {
    if (role === 'manager' && activeTab === 'simulator' && recs.length === 0) {
      api
        .get('/ai/reorder-recommendations')
        .then((res) => {
          const list = res.data || [];
          setRecs(list);
          if (list.length > 0) {
            setSelectedProductId(String(list[0].product_id));
            setOrderQtyInput(list[0].recommended_quantity || 20);
          }
        })
        .catch(() => {});
    }
  }, [activeTab, role]);

  const handleNewConversation = () => {
    setActiveConversationId(null);
    setErrorBanner('');
    setMessages([buildWelcomeMessage(role, config)]);
  };

  const handleLoadConversation = async (convId) => {
    setErrorBanner('');
    try {
      const res = await api.get(`/ai/assistant/conversations/${convId}`);
      const conv = res.data;
      setActiveConversationId(conv.id);
      const hydrated = (conv.messages || []).map((m) => {
        const p = m.structured_payload || {};
        return {
          role: m.sender === 'user' ? 'user' : 'assistant',
          text: m.content,
          tables: p.tables || [],
          charts: p.charts || [],
          sources: p.sources || [],
          source_timestamp: p.source_timestamp || m.created_at,
          provider_meta: p.provider_meta || null,
          proposed_action: p.proposed_action || null,
          suggested_actions: p.suggested_actions || [],
        };
      });
      setMessages(hydrated.length > 0 ? hydrated : [buildWelcomeMessage(role, config)]);
    } catch (err) {
      setErrorBanner(err.response?.data?.detail || 'Failed to load conversation history.');
    }
  };

  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    try {
      await api.delete(`/ai/assistant/conversations/${convId}`);
      setConversations((prev) => prev.filter((c) => c.id !== convId));
      if (activeConversationId === convId) {
        handleNewConversation();
      }
    } catch (err) {
      setErrorBanner(err.response?.data?.detail || 'Failed to delete conversation.');
    }
  };

  const handleClearAll = async () => {
    if (!window.confirm('Clear all saved AI conversation history in this portal?')) return;
    try {
      await api.delete('/ai/assistant/conversations');
      setConversations([]);
      handleNewConversation();
    } catch (err) {
      setErrorBanner(err.response?.data?.detail || 'Failed to clear conversations.');
    }
  };

  const handleSend = async (queryText) => {
    const textToSend = (queryText ?? inputQuery).trim();
    if (!textToSend || loading) return;

    setErrorBanner('');
    setInputQuery('');
    setLoading(true);

    const userMsg = { role: 'user', text: textToSend };
    const assistantPlaceholderIndex = messages.length + 1;
    setMessages((prev) => [...prev, userMsg, { role: 'assistant', text: '' }]);

    const requestBody = {
      question: textToSend,
      conversation_id: activeConversationId,
      target_store_id: role === 'platform_admin' && selectedPlatformStoreId ? parseInt(selectedPlatformStoreId, 10) : null,
    };

    try {
      const token = localStorage.getItem('stocksense_access_token') ?? sessionStorage.getItem('stocksense_access_token');
      const storeId = localStorage.getItem('stocksense_current_store_id') ?? sessionStorage.getItem('stocksense_current_store_id');

      const headers = { 'Content-Type': 'application/json' };
      if (token) headers.Authorization = `Bearer ${token}`;
      if (storeId && role !== 'platform_admin') headers['X-Store-Id'] = storeId;

      const resp = await fetch(`${API_BASE_URL}/ai/assistant/stream`, {
        method: 'POST',
        headers,
        body: JSON.stringify(requestBody),
      });

      if (!resp.ok || !resp.body) {
        throw new Error(`HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder('utf-8');
      let buffer = '';
      let meta = {};
      let streamedText = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const frames = buffer.split('\n\n');
        buffer = frames.pop() || '';

        for (const frame of frames) {
          const lines = frame.split('\n');
          let evtType = 'message';
          let evtData = '';
          for (const line of lines) {
            if (line.startsWith('event:')) evtType = line.slice(6).trim();
            else if (line.startsWith('data:')) evtData += line.slice(5).trim();
          }
          if (!evtData) continue;
          const parsed = JSON.parse(evtData);
          if (evtType === 'meta') {
            meta = parsed;
            if (parsed.conversation_id) {
              setActiveConversationId(parsed.conversation_id);
            }
          } else if (evtType === 'chunk') {
            streamedText += parsed.delta || '';
            setMessages((prev) =>
              prev.map((m, idx) =>
                idx === assistantPlaceholderIndex
                  ? {
                      role: 'assistant',
                      text: streamedText,
                      tables: meta.tables || [],
                      charts: meta.charts || [],
                      sources: meta.sources || [],
                      source_timestamp: meta.source_timestamp,
                      provider_meta: meta.provider_meta,
                      proposed_action: meta.proposed_action,
                      suggested_actions: meta.suggested_actions,
                    }
                  : m
              )
            );
          } else if (evtType === 'done') {
            streamedText = parsed.answer || streamedText;
          }
        }
      }

      const convRes = await api.get('/ai/assistant/conversations');
      setConversations(convRes.data || []);
    } catch (streamErr) {
      // Fallback gracefully to standard POST /chat if streaming fails
      try {
        const res = await api.post('/ai/assistant/chat', requestBody);
        const data = res.data;
        if (data.conversation_id) setActiveConversationId(data.conversation_id);
        setMessages((prev) =>
          prev.map((m, idx) =>
            idx === assistantPlaceholderIndex
              ? {
                  role: 'assistant',
                  text: data.answer,
                  tables: data.tables || [],
                  charts: data.charts || [],
                  sources: data.sources || [],
                  source_timestamp: data.source_timestamp,
                  provider_meta: data.provider_meta,
                  proposed_action: data.proposed_action,
                  suggested_actions: data.suggested_actions,
                }
              : m
          )
        );
      } catch (chatErr) {
        const errMsg = chatErr.response?.data?.detail || 'Unable to reach StockSense AI Intelligence service.';
        setErrorBanner(errMsg);
        setMessages((prev) =>
          prev.map((m, idx) =>
            idx === assistantPlaceholderIndex ? { role: 'assistant', text: `Error: ${errMsg}` } : m
          )
        );
      }
    } finally {
      setLoading(false);
    }
  };

  const selectedRec = recs.find((r) => String(r.product_id) === String(selectedProductId));
  const dailyDemand = selectedRec?.average_daily_demand || 1;
  const currentAvail = selectedRec?.available_stock || 0;
  const incomingPo = selectedRec?.incoming_po_stock || 0;
  const unitCost = selectedRec?.supplier_purchase_price || 0;
  const effectiveUnitCost = unitCost * (1 - simDiscountPct / 100);
  const projectedTotalCost = orderQtyInput * effectiveUnitCost;
  const projectedDaysCover =
    dailyDemand > 0 ? Math.round((currentAvail + incomingPo + Number(orderQtyInput || 0)) / dailyDemand) : 0;

  return (
    <div className="space-y-4 font-sans">
      {/* Workspace Header & Mode Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
              StockSense AI Inventory Copilot
            </h1>
            <Badge
              variant={role === 'platform_admin' ? 'purple' : role === 'manager' ? 'primary' : 'info'}
              size="sm"
            >
              {role === 'platform_admin'
                ? 'PLATFORM GLOBAL'
                : `${role.toUpperCase()} • ${config?.store?.code || currentStore?.code || 'STORE'}`}
            </Badge>
            {config?.provider && (
              <span className="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border border-emerald-500/20">
                <ShieldCheck className="w-3 h-3" />
                {config.provider.provider.toUpperCase()} • {config.provider.model}
              </span>
            )}
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Grounded database intelligence across inventory, FEFO expiry batches, ML demand forecasting, sales, suppliers, and confirmation-gated actions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {role === 'platform_admin' && config?.available_stores?.length > 0 && activeTab === 'copilot' && (
            <select
              value={selectedPlatformStoreId}
              onChange={(e) => setSelectedPlatformStoreId(e.target.value)}
              aria-label="Inspect specific store"
              className="px-2.5 py-1.5 rounded-lg text-xs bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] text-slate-800 dark:text-slate-200"
            >
              <option value="">All Registered Stores (Global)</option>
              {config.available_stores.map((s) => (
                <option key={s.id} value={String(s.id)}>
                  Inspect: {s.name} ({s.code})
                </option>
              ))}
            </select>
          )}

          {role === 'manager' && (
            <div className="flex rounded-lg border border-slate-200/80 dark:border-white/[0.08] p-0.5 bg-slate-50 dark:bg-obsidian-900 text-xs">
              <button
                onClick={() => setActiveTab('copilot')}
                className={`px-3 py-1.5 rounded-md font-medium flex items-center gap-1.5 transition ${
                  activeTab === 'copilot'
                    ? 'bg-white dark:bg-obsidian-800 text-slate-900 dark:text-white shadow-2xs'
                    : 'text-slate-500 dark:text-slate-400'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5 text-emerald-500" />
                <span>AI Copilot</span>
              </button>
              <button
                onClick={() => setActiveTab('simulator')}
                className={`px-3 py-1.5 rounded-md font-medium flex items-center gap-1.5 transition ${
                  activeTab === 'simulator'
                    ? 'bg-white dark:bg-obsidian-800 text-slate-900 dark:text-white shadow-2xs'
                    : 'text-slate-500 dark:text-slate-400'
                }`}
              >
                <Sliders className="w-3.5 h-3.5 text-blue-500" />
                <span>Decision Simulator</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {errorBanner && (
        <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 flex items-center gap-2 text-xs text-rose-700 dark:text-rose-300">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorBanner}</span>
        </div>
      )}

      {activeTab === 'copilot' ? (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 h-[calc(100vh-11.5rem)] min-h-[540px]">
          {/* Left Conversation Sidebar */}
          <aside className="lg:col-span-3 flex flex-col bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl overflow-hidden shadow-subtle">
            <div className="p-3 border-b border-slate-100 dark:border-white/[0.06] space-y-2">
              <Button
                variant="primary"
                size="sm"
                className="w-full justify-center"
                onClick={handleNewConversation}
                icon={MessageSquarePlus}
              >
                New Conversation
              </Button>
              <Button
                variant="secondary"
                size="sm"
                className="w-full justify-center"
                onClick={() =>
                  handleSend(
                    role === 'platform_admin'
                      ? 'Give me a global store health comparison and onboarding summary'
                      : role === 'manager'
                      ? "Give me today's Daily AI Operations Briefing"
                      : 'Which products are low or out of stock right now?'
                  )
                }
                icon={FileText}
              >
                {role === 'platform_admin' ? 'Global Briefing' : 'Daily AI Briefing'}
              </Button>
            </div>

            <div className="px-3 py-2 flex items-center justify-between text-[10px] font-mono uppercase tracking-wider text-slate-400">
              <span>History ({conversations.length})</span>
              {conversations.length > 0 && (
                <button
                  type="button"
                  onClick={handleClearAll}
                  className="text-rose-500 hover:underline font-semibold"
                >
                  Clear All
                </button>
              )}
            </div>

            <div className="flex-1 overflow-y-auto px-2 pb-2 space-y-1">
              {conversations.length === 0 ? (
                <div className="py-8 px-3 text-center text-[11px] text-slate-400">
                  No saved threads yet. Ask a question to begin.
                </div>
              ) : (
                conversations.map((c) => (
                  <div
                    key={c.id}
                    onClick={() => handleLoadConversation(c.id)}
                    className={`group flex items-center justify-between gap-2 px-2.5 py-2 rounded-lg text-xs cursor-pointer transition ${
                      activeConversationId === c.id
                        ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 font-semibold border border-emerald-500/20'
                        : 'text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-white/[0.04]'
                    }`}
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <MessageSquare className="w-3.5 h-3.5 shrink-0 opacity-60" />
                      <span className="truncate">{c.title}</span>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => handleDeleteConversation(e, c.id)}
                      className="opacity-0 group-hover:opacity-100 p-1 text-slate-400 hover:text-rose-500 transition"
                      title="Delete thread"
                    >
                      <Trash2 className="w-3 h-3" />
                    </button>
                  </div>
                ))
              )}
            </div>
          </aside>

          {/* Main Intelligence Chat Canvas */}
          <div className="lg:col-span-9 flex flex-col bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08] rounded-xl overflow-hidden shadow-subtle">
            <div className="px-5 py-3 border-b border-slate-100 dark:border-white/[0.06] flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-emerald-500 to-teal-700 flex items-center justify-center text-white font-mono font-bold text-[10px]">
                  AI
                </div>
                <div>
                  <div className="text-xs font-bold text-slate-900 dark:text-white">
                    {activeConversationId ? `Session #${activeConversationId}` : 'Live Intelligence Session'}
                  </div>
                  <div className="text-[10px] font-mono text-slate-400">
                    Read-only parameterized telemetry • Confirmation-gated actions
                  </div>
                </div>
              </div>
              <Button variant="ghost" size="sm" onClick={handleNewConversation} icon={RefreshCw}>
                Reset View
              </Button>
            </div>

            <div className="flex-1 overflow-y-auto p-5 space-y-5">
              {messages.map((m, idx) => (
                <div
                  key={idx}
                  className={`flex gap-3 max-w-4xl ${m.role === 'user' ? 'ml-auto flex-row-reverse' : ''}`}
                >
                  {m.role === 'assistant' && (
                    <div className="w-7 h-7 rounded-lg bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-600 dark:text-emerald-400 shrink-0 font-mono text-[10px] font-bold">
                      SS
                    </div>
                  )}
                  <div
                    className={`p-4 rounded-xl text-xs ${
                      m.role === 'user'
                        ? 'bg-slate-900 text-white dark:bg-white dark:text-obsidian-950 font-medium rounded-tr-none max-w-xl'
                        : 'bg-slate-50/90 dark:bg-obsidian-850 border border-slate-200/80 dark:border-white/[0.08] text-slate-800 dark:text-slate-200 rounded-tl-none w-full'
                    }`}
                  >
                    {m.role === 'user' ? (
                      m.text
                    ) : m.text === '' && loading && idx === messages.length - 1 ? (
                      <div className="flex items-center gap-2 font-mono text-[11px] text-slate-400">
                        <div className="w-3.5 h-3.5 border-2 border-emerald-500 border-t-transparent rounded-full animate-spin" />
                        <span>Querying verified telemetry &amp; streaming insights...</span>
                      </div>
                    ) : (
                      <AssistantRichContent message={m} />
                    )}

                    {m.suggested_actions && m.suggested_actions.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-slate-200/60 dark:border-white/[0.06] flex flex-wrap gap-1.5">
                        {m.suggested_actions.map((act, i) => (
                          <button
                            key={i}
                            type="button"
                            onClick={() => {
                              if (act.path) {
                                navigate(mapAssistantPath(act.path, portalPrefix));
                              } else if (act.query) {
                                handleSend(act.query);
                              }
                            }}
                            className="px-2.5 py-1 rounded-md text-[11px] font-mono bg-white dark:bg-obsidian-900 text-slate-700 dark:text-slate-300 border border-slate-200/80 dark:border-white/[0.08] hover:border-emerald-500/40 transition flex items-center gap-1.5"
                          >
                            <span>{act.label}</span>
                            <ArrowRight className="w-3 h-3 text-slate-400" />
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              <div ref={threadEndRef} />
            </div>

            <div className="p-3.5 border-t border-slate-100 dark:border-white/[0.06] bg-slate-50/50 dark:bg-obsidian-950/40">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  handleSend();
                }}
                className="relative flex items-center"
              >
                <input
                  type="text"
                  value={inputQuery}
                  onChange={(e) => setInputQuery(e.target.value)}
                  placeholder="Ask about stock levels, expiry batches, 7d demand forecast, reorders, sales, or propose an action..."
                  className="w-full pl-4 pr-12 py-2.5 rounded-lg text-xs bg-white dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] focus:outline-none focus:ring-1 focus:ring-emerald-500 transition text-slate-900 dark:text-white"
                />
                <button
                  type="submit"
                  disabled={!inputQuery.trim() || loading}
                  aria-label="Send message"
                  className="absolute right-1.5 p-1.5 rounded-md bg-emerald-600 text-white disabled:opacity-30 hover:bg-emerald-700 transition"
                >
                  <Send className="w-3.5 h-3.5" />
                </button>
              </form>
            </div>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card title="Replenishment What-If Parameters" subtitle="Adjust order size and supplier bulk discount">
            <div className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold mb-1.5 text-slate-700 dark:text-slate-300">Select SKU</label>
                <select
                  value={selectedProductId}
                  onChange={(e) => {
                    setSelectedProductId(e.target.value);
                    const rec = recs.find((x) => String(x.product_id) === e.target.value);
                    if (rec) setOrderQtyInput(rec.recommended_quantity || 20);
                  }}
                  className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200 dark:border-white/[0.08] text-slate-900 dark:text-white"
                >
                  {recs.map((r) => (
                    <option key={r.product_id} value={r.product_id}>
                      {r.product_name} ({r.sku}) — Avail: {r.available_stock}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <div className="flex justify-between mb-1">
                  <label className="font-semibold text-slate-700 dark:text-slate-300">Simulated Order Quantity</label>
                  <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400">{orderQtyInput} units</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={500}
                  step={5}
                  value={orderQtyInput}
                  onChange={(e) => setOrderQtyInput(Number(e.target.value))}
                  className="w-full accent-emerald-600"
                />
              </div>

              <div>
                <div className="flex justify-between mb-1">
                  <label className="font-semibold text-slate-700 dark:text-slate-300">Volume Supplier Discount (%)</label>
                  <span className="font-mono font-bold text-blue-600 dark:text-blue-400">{simDiscountPct}%</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={30}
                  step={1}
                  value={simDiscountPct}
                  onChange={(e) => setSimDiscountPct(Number(e.target.value))}
                  className="w-full accent-blue-600"
                />
              </div>
            </div>
          </Card>

          <Card title="Projected Operational Impact" subtitle="Live simulation output grounded on ML demand telemetry">
            {!selectedRec ? (
              <p className="text-xs text-slate-400 py-8 text-center">No active optimization SKUs available.</p>
            ) : (
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/60 dark:border-white/[0.06]">
                    <span className="text-[10px] font-mono text-slate-400 block">PROJECTED DAYS COVERAGE</span>
                    <span className="text-xl font-bold font-mono text-emerald-600 dark:text-emerald-400">{projectedDaysCover} days</span>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/60 dark:border-white/[0.06]">
                    <span className="text-[10px] font-mono text-slate-400 block">PROJECTED PO OUTLAY</span>
                    <span className="text-xl font-bold font-mono text-slate-900 dark:text-white">${projectedTotalCost.toFixed(2)}</span>
                  </div>
                </div>
                <div className="text-xs space-y-1.5 text-slate-600 dark:text-slate-400 font-mono">
                  <p>• Avg Daily Demand: {dailyDemand.toFixed(2)} units/day</p>
                  <p>• Supplier Lead Time: {selectedRec.lead_time_days} days • MOQ: {selectedRec.supplier_moq || 1}</p>
                  <p>• Reorder Point (ROP): {selectedRec.reorder_point} units</p>
                  <p>• Current + Open PO: {currentAvail} + {incomingPo} units</p>
                </div>
                <Badge variant={projectedDaysCover < 14 ? 'warning' : 'success'} size="sm">
                  {projectedDaysCover < 14 ? 'WARNING: Coverage under 14-day target' : 'OPTIMAL: Buffer coverage secured'}
                </Badge>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
};
