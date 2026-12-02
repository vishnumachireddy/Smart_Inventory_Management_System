import React, { useState } from 'react';
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
  Legend,
} from 'recharts';
import {
  Database,
  Clock,
  ShieldAlert,
  CheckCircle2,
  XCircle,
  Play,
  Cpu,
} from 'lucide-react';
import api from '../../services/api';
import { Badge, Button } from '../common/UIComponents';

const renderInline = (text) => {
  if (!text) return null;
  const parts = String(text).split(/(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**')) {
      return <strong key={idx} className="font-semibold text-slate-950 dark:text-white">{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('`') && part.endsWith('`')) {
      return (
        <code key={idx} className="px-1.5 py-0.5 rounded bg-slate-200/70 dark:bg-obsidian-950 font-mono text-[11px] text-emerald-700 dark:text-emerald-300">
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return <em key={idx} className="italic text-slate-600 dark:text-slate-300">{part.slice(1, -1)}</em>;
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
};

export const MarkdownBlock = ({ content }) => {
  if (!content) return null;
  const lines = String(content).split('\n');
  const blocks = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    // Markdown table block
    if (line.trim().startsWith('|') && i + 1 < lines.length && lines[i + 1].trim().startsWith('|') && lines[i + 1].includes('---')) {
      const parseRow = (rowStr) =>
        rowStr
          .trim()
          .replace(/^\|/, '')
          .replace(/\|$/, '')
          .split('|')
          .map((c) => c.trim());

      const headers = parseRow(line);
      i += 2;
      const bodyRows = [];
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        bodyRows.push(parseRow(lines[i]));
        i += 1;
      }
      blocks.push({ type: 'table', headers, rows: bodyRows });
      continue;
    }

    if (line.trim().startsWith('### ')) {
      blocks.push({ type: 'h3', text: line.trim().slice(4) });
    } else if (line.trim().startsWith('#### ')) {
      blocks.push({ type: 'h4', text: line.trim().slice(5) });
    } else if (line.trim().startsWith('> ')) {
      blocks.push({ type: 'quote', text: line.trim().slice(2) });
    } else if (line.trim() === '---') {
      blocks.push({ type: 'hr' });
    } else if (/^[-•]\s+/.test(line.trim())) {
      blocks.push({ type: 'li', text: line.trim().replace(/^[-•]\s+/, '') });
    } else if (/^\d+\.\s+/.test(line.trim())) {
      blocks.push({ type: 'oli', num: line.trim().match(/^(\d+)\./)[1], text: line.trim().replace(/^\d+\.\s+/, '') });
    } else if (line.trim() !== '') {
      blocks.push({ type: 'p', text: line });
    }
    i += 1;
  }

  return (
    <div className="space-y-2 text-xs leading-relaxed">
      {blocks.map((blk, idx) => {
        if (blk.type === 'h3') {
          return (
            <h3 key={idx} className="text-sm font-bold text-slate-900 dark:text-white tracking-tight pt-1">
              {renderInline(blk.text)}
            </h3>
          );
        }
        if (blk.type === 'h4') {
          return (
            <h4 key={idx} className="text-xs font-bold uppercase tracking-wider font-mono text-slate-600 dark:text-slate-300 pt-1">
              {renderInline(blk.text)}
            </h4>
          );
        }
        if (blk.type === 'quote') {
          return (
            <div key={idx} className="pl-3 py-1.5 border-l-2 border-amber-500/70 bg-amber-50/60 dark:bg-amber-950/20 text-[11px] text-amber-900 dark:text-amber-200 rounded-r-md">
              {renderInline(blk.text)}
            </div>
          );
        }
        if (blk.type === 'hr') {
          return <hr key={idx} className="border-slate-200/70 dark:border-white/[0.08] my-2" />;
        }
        if (blk.type === 'li') {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 mt-1.5 shrink-0" />
              <div>{renderInline(blk.text)}</div>
            </div>
          );
        }
        if (blk.type === 'oli') {
          return (
            <div key={idx} className="flex items-start gap-2 pl-1">
              <span className="font-mono font-bold text-emerald-600 dark:text-emerald-400 shrink-0">{blk.num}.</span>
              <div>{renderInline(blk.text)}</div>
            </div>
          );
        }
        if (blk.type === 'table') {
          return (
            <div key={idx} className="my-2 overflow-x-auto rounded-lg border border-slate-200/80 dark:border-white/[0.08] bg-white dark:bg-obsidian-900">
              <table className="w-full text-left text-[11px]">
                <thead className="bg-slate-50 dark:bg-obsidian-850 text-slate-500 dark:text-slate-400 font-mono uppercase text-[10px]">
                  <tr>
                    {blk.headers.map((h, hIdx) => (
                      <th key={hIdx} className="px-3 py-2 border-b border-slate-200/70 dark:border-white/[0.06] whitespace-nowrap">
                        {renderInline(h)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-white/[0.04]">
                  {blk.rows.map((row, rIdx) => (
                    <tr key={rIdx} className="hover:bg-slate-50/70 dark:hover:bg-white/[0.02]">
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="px-3 py-1.5 whitespace-nowrap">
                          {renderInline(cell)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }
        return <p key={idx}>{renderInline(blk.text)}</p>;
      })}
    </div>
  );
};

export const AssistantRichContent = ({ message, onActionComplete }) => {
  const [actionState, setActionState] = useState(message.proposed_action || null);
  const [executing, setExecuting] = useState(false);
  const [actionError, setActionError] = useState('');

  const handleConfirmAction = async () => {
    if (!actionState?.action_token || executing) return;
    setExecuting(true);
    setActionError('');
    try {
      const res = await api.post(`/ai/assistant/actions/${actionState.action_token}/confirm`);
      setActionState({
        ...actionState,
        status: res.data.status,
        execution_result: res.data.result,
        executed_at: res.data.executed_at,
      });
      if (onActionComplete) onActionComplete(res.data);
    } catch (err) {
      setActionError(err.response?.data?.detail || 'Failed to execute proposed action.');
    } finally {
      setExecuting(false);
    }
  };

  const handleCancelAction = async () => {
    if (!actionState?.action_token || executing) return;
    setExecuting(true);
    setActionError('');
    try {
      const res = await api.post(`/ai/assistant/actions/${actionState.action_token}/cancel`);
      setActionState({ ...actionState, status: res.data.status });
    } catch (err) {
      setActionError(err.response?.data?.detail || 'Failed to cancel action.');
    } finally {
      setExecuting(false);
    }
  };

  return (
    <div className="space-y-3">
      <MarkdownBlock content={message.text} />

      {/* Structured Charts */}
      {Array.isArray(message.charts) &&
        message.charts.map((chart, cIdx) => (
          <div
            key={cIdx}
            className="p-3.5 rounded-xl bg-white dark:bg-obsidian-900 border border-slate-200/80 dark:border-white/[0.08]"
          >
            <div className="text-[11px] font-bold text-slate-800 dark:text-slate-200 mb-2">
              {chart.title}
            </div>
            <div className="h-44 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chart.data || []} margin={{ top: 4, right: 8, left: -16, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.18} />
                  <XAxis dataKey={chart.xKey || 'date'} tick={{ fontSize: 10 }} />
                  <YAxis tick={{ fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      fontSize: '11px',
                      borderRadius: '8px',
                      border: '1px solid rgba(148,163,184,0.25)',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '10px' }} />
                  {(chart.series || []).map((s) => (
                    <Bar key={s.key} dataKey={s.key} name={s.label} fill={s.color || '#10B981'} radius={[4, 4, 0, 0]} />
                  ))}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        ))}

      {/* Confirmation-Gated Action Card */}
      {actionState && (
        <div className="p-3.5 rounded-xl bg-white dark:bg-obsidian-900 border border-amber-300/70 dark:border-amber-700/50 space-y-2.5">
          <div className="flex items-start justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-500 shrink-0" />
              <span className="font-bold text-xs text-slate-900 dark:text-white">{actionState.title}</span>
            </div>
            <Badge
              variant={
                actionState.status === 'confirmed'
                  ? 'success'
                  : actionState.status === 'cancelled'
                  ? 'danger'
                  : 'warning'
              }
              size="sm"
            >
              {String(actionState.status || 'pending').toUpperCase()}
            </Badge>
          </div>

          <div className="text-[11px] text-slate-600 dark:text-slate-300">
            <MarkdownBlock content={actionState.summary} />
          </div>

          {Array.isArray(actionState.affected_records) && actionState.affected_records.length > 0 && (
            <div className="p-2 rounded-lg bg-slate-50 dark:bg-obsidian-850 border border-slate-200/70 dark:border-white/[0.06] font-mono text-[10px] text-slate-600 dark:text-slate-300 overflow-x-auto">
              {actionState.affected_records.map((rec, rIdx) => (
                <div key={rIdx} className="truncate">
                  {Object.entries(rec)
                    .filter(([k]) => k !== 'explanation' && k !== 'alternative_suppliers' && k !== 'open_pos')
                    .slice(0, 6)
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(' • ')}
                </div>
              ))}
            </div>
          )}

          {actionError && (
            <div className="text-[11px] text-rose-600 dark:text-rose-400 font-medium">{actionError}</div>
          )}

          {actionState.execution_result && (
            <div className="p-2.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 text-[11px] text-emerald-800 dark:text-emerald-200 flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0 text-emerald-500 mt-0.5" />
              <div>
                <div className="font-semibold">{actionState.execution_result.message}</div>
                {actionState.execution_result.csv_preview && (
                  <pre className="mt-1.5 text-[10px] font-mono whitespace-pre-wrap opacity-90">
                    {actionState.execution_result.csv_preview}
                  </pre>
                )}
              </div>
            </div>
          )}

          {actionState.status === 'pending' && (
            <div className="flex items-center gap-2 pt-1">
              <Button
                size="sm"
                variant="primary"
                onClick={handleConfirmAction}
                loading={executing}
                icon={Play}
              >
                Confirm &amp; Execute
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={handleCancelAction}
                disabled={executing}
                icon={XCircle}
              >
                Cancel
              </Button>
            </div>
          )}
        </div>
      )}

      {/* Grounding Sources & Provider Metadata */}
      {(message.sources?.length > 0 || message.source_timestamp || message.provider_meta) && (
        <div className="pt-2 border-t border-slate-200/60 dark:border-white/[0.06] flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] font-mono text-slate-400">
          {message.source_timestamp && (
            <span className="inline-flex items-center gap-1">
              <Clock className="w-3 h-3" /> Verified {new Date(message.source_timestamp).toLocaleTimeString()}
            </span>
          )}
          {message.sources?.length > 0 && (
            <span className="inline-flex items-center gap-1">
              <Database className="w-3 h-3" />
              Sources: {message.sources.map((s) => `${s.table} (${s.records})`).join(', ')}
            </span>
          )}
          {message.provider_meta?.provider_used && (
            <span className="inline-flex items-center gap-1">
              <Cpu className="w-3 h-3" />
              {message.provider_meta.provider_used}:{message.provider_meta.model_used}
            </span>
          )}
          {message.provider_meta?.provider_notice && (
            <span className="text-amber-500">{message.provider_meta.provider_notice}</span>
          )}
        </div>
      )}
    </div>
  );
};
