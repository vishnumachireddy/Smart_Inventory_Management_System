import React, { useState } from 'react';
import { Bot, Send, Sparkles, ArrowRight, CornerDownLeft, ShieldCheck } from 'lucide-react';
import api from '../services/api';
import { Button } from '../components/common/UIComponents';
import { useNavigate } from 'react-router-dom';

export const AIAssistant = () => {
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      text: "Hello! I am your **StockSense Inventory Assistant**. I have real-time access to your store's verified database. How can I help you optimize your stock today?",
      suggested_actions: [
        { label: 'Which products are low in stock?', query: 'Which products are low in stock?' },
        { label: 'What should I reorder today?', query: 'What should I reorder today?' },
        { label: 'Show products expiring this month', query: 'Show products expiring this month' },
        { label: 'What is my total inventory valuation?', query: 'What is my total inventory valuation?' },
      ],
    },
  ]);
  const [inputQuery, setInputQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();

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
          text: 'Sorry, I encountered an error retrieving data from the store database.',
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-[calc(100vh-6.5rem)] flex flex-col bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl overflow-hidden shadow-xl">
      {/* Header */}
      <div className="px-6 py-4 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-2xl bg-gradient-to-tr from-brand-600 to-indigo-500 flex items-center justify-center text-white shadow-md shadow-brand-500/20">
            <Bot className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
              StockSense AI Copilot
              <span className="flex items-center gap-1 text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 dark:bg-emerald-950 text-emerald-600 dark:text-emerald-400 border border-emerald-200 dark:border-emerald-800">
                <ShieldCheck className="w-3 h-3" /> Grounded DB Queries
              </span>
            </h2>
            <p className="text-[11px] text-slate-400">Zero hallucinations • Strict store data isolation</p>
          </div>
        </div>
      </div>

      {/* Messages Thread */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {messages.map((m, idx) => (
          <div
            key={idx}
            className={`flex gap-3 max-w-3xl ${m.role === 'user' ? 'ml-auto flex-row-reverse' : ''}`}
          >
            {m.role === 'assistant' && (
              <div className="w-8 h-8 rounded-xl bg-brand-50 dark:bg-brand-950/80 border border-brand-200 dark:border-brand-800 flex items-center justify-center text-brand-600 shrink-0">
                <Sparkles className="w-4 h-4" />
              </div>
            )}
            <div
              className={`p-4 rounded-2xl text-xs leading-relaxed ${
                m.role === 'user'
                  ? 'bg-brand-600 text-white font-medium rounded-tr-none'
                  : 'bg-slate-50 dark:bg-slate-800/60 border border-slate-200/80 dark:border-slate-800 text-slate-800 dark:text-slate-200 rounded-tl-none whitespace-pre-line'
              }`}
            >
              {m.text}

              {/* Action Buttons / Navigation links */}
              {m.suggested_actions && (
                <div className="mt-4 pt-3 border-t border-slate-200/60 dark:border-slate-700/60 flex flex-wrap gap-2">
                  {m.suggested_actions.map((act, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => {
                        if (act.path) {
                          navigate(act.path);
                        } else if (act.query) {
                          handleSend(act.query);
                        }
                      }}
                      className="px-3 py-1.5 rounded-xl text-xs font-semibold bg-white dark:bg-slate-800 text-brand-600 dark:text-brand-300 border border-brand-200 dark:border-brand-800 hover:bg-brand-50 dark:hover:bg-brand-950 transition flex items-center gap-1.5 shadow-sm"
                    >
                      <span>{act.label}</span>
                      <ArrowRight className="w-3 h-3" />
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {loading && (
          <div className="flex gap-3 max-w-md">
            <div className="w-8 h-8 rounded-xl bg-brand-50 dark:bg-brand-950/80 border border-brand-200 dark:border-brand-800 flex items-center justify-center text-brand-600 shrink-0">
              <Sparkles className="w-4 h-4" />
            </div>
            <div className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-800/60 border border-slate-200 dark:border-slate-800 text-xs text-slate-400 flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-brand-500 animate-bounce" />
              <div className="w-2 h-2 rounded-full bg-brand-500 animate-bounce delay-100" />
              <div className="w-2 h-2 rounded-full bg-brand-500 animate-bounce delay-200" />
              <span className="ml-1 font-medium">Querying store ledger...</span>
            </div>
          </div>
        )}
      </div>

      {/* Input bar */}
      <div className="p-4 border-t border-slate-100 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-900/50">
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
            placeholder="Ask anything about inventory, sales, reorders, or expiry dates..."
            className="w-full pl-5 pr-14 py-3 rounded-2xl text-xs bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 focus:outline-none focus:border-brand-500 shadow-sm"
          />
          <button
            type="submit"
            disabled={!inputQuery.trim() || loading}
            className="absolute right-2 p-2 rounded-xl bg-brand-600 text-white disabled:opacity-40 hover:bg-brand-700 transition"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
};
