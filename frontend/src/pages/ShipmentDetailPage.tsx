import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  UserCog,
  Bot,
  Send,
  Bell,
  Play,
  ExternalLink,
  ShieldBan,
  Package,
} from 'lucide-react';
import { api } from '../api';
import type { ShipmentDetail } from '../types';
import { LanguageBadge, ReasonLabel, SourceBadge, StatusBadge } from '../components/StatusBadge';
import { Timeline } from '../components/Timeline';

export function ShipmentDetailPage() {
  const { awb = '' } = useParams();
  const [detail, setDetail] = useState<ShipmentDetail | null>(null);
  const [opsText, setOpsText] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    try {
      const d = await api.shipmentDetail(awb);
      setDetail(d);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load shipment');
    }
  }

  useEffect(() => {
    void load();
  }, [awb]);

  async function act(fn: () => Promise<unknown>, okMsg: string) {
    setBusy(true);
    setNotice(null);
    setError(null);
    try {
      await fn();
      setNotice(okMsg);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed');
    } finally {
      setBusy(false);
    }
  }

  async function handleSendOps(e: React.FormEvent) {
    e.preventDefault();
    if (!opsText.trim()) return;
    await act(() => api.opsMessage(awb, opsText.trim()), 'Message sent as Ops Agent.');
    setOpsText('');
  }

  if (error && !detail) {
    return (
      <div className="space-y-4">
        <Link to="/shipments" className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline">
          <ArrowLeft className="h-4 w-4" /> Back to shipments
        </Link>
        <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}</div>
      </div>
    );
  }

  if (!detail) {
    return <div className="h-64 animate-pulse rounded-xl border border-slate-200 bg-white" />;
  }

  const latestConv = detail.conversations[0];

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <Link to="/shipments" className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to shipments
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">{detail.awb}</h1>
            <StatusBadge status={detail.status} />
            <SourceBadge source={detail.data_source} />
            <LanguageBadge lang={detail.latest_language || detail.preferred_language} />
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {detail.brand} • <ReasonLabel reason={detail.reason_code} /> • Attempt #{detail.attempt_no} • ₹{Math.round(detail.cod_amount)} {detail.payment_mode}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!detail.opt_out && !latestConv && (
            <button
              disabled={busy}
              onClick={() => act(() => api.startConversation(detail.awb), 'AI rescue conversation started.')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-700 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              <Play className="h-3.5 w-3.5" /> Start AI Outreach
            </button>
          )}
          {!detail.opt_out && latestConv && !detail.human_takeover && (
            <button
              disabled={busy}
              onClick={() => act(() => api.takeover(detail.awb), 'Human takeover enabled. AI paused for this shipment.')}
              className="inline-flex items-center gap-1.5 rounded-lg bg-purple-700 px-3 py-2 text-xs font-semibold text-white hover:bg-purple-800 disabled:opacity-60"
            >
              <UserCog className="h-3.5 w-3.5" /> Take Over
            </button>
          )}
          {!detail.opt_out && detail.human_takeover && (
            <button
              disabled={busy}
              onClick={() => act(() => api.release(detail.awb), 'Returned conversation to AI agent.')}
              className="inline-flex items-center gap-1.5 rounded-lg border border-purple-300 bg-purple-50 px-3 py-2 text-xs font-semibold text-purple-800 hover:bg-purple-100 disabled:opacity-60"
            >
              <Bot className="h-3.5 w-3.5" /> Return to AI
            </button>
          )}
          {!detail.opt_out && latestConv && (
            <button
              disabled={busy || detail.reminder_sent}
              onClick={() =>
                act(async () => {
                  const res = await api.remind(detail.awb);
                  if (!res.sent) throw new Error(res.message);
                }, 'Single follow-up reminder sent.')
              }
              title={detail.reminder_sent ? 'Only 1 reminder allowed per policy' : 'Send single reminder'}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Bell className="h-3.5 w-3.5" />
              {detail.reminder_sent ? 'Reminder Sent (1/1)' : 'Send Reminder (0/1)'}
            </button>
          )}
          {latestConv && (
            <Link
              to={`/chat?conversation=${encodeURIComponent(latestConv.id)}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
            >
              Open Customer View <ExternalLink className="h-3.5 w-3.5" />
            </Link>
          )}
        </div>
      </div>

      {notice && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800">{notice}</div>}
      {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">{error}</div>}
      {detail.opt_out && (
        <div className="flex items-center gap-2 rounded-lg border border-zinc-300 bg-zinc-100 px-4 py-2.5 text-xs font-medium text-zinc-800">
          <ShieldBan className="h-4 w-4" />
          Customer opted out via STOP. Outbound messaging and reminders are permanently blocked.
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Conversation Panel */}
        <div className="lg:col-span-2 flex flex-col rounded-xl border border-slate-200 bg-white shadow-xs overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/70 px-4 py-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Conversation History</h2>
              <p className="text-[11px] text-slate-500">
                {latestConv ? `Conversation ${latestConv.id.slice(0, 8)} • source: ${latestConv.source}` : 'No conversation yet'}
              </p>
            </div>
            {detail.human_takeover && (
              <span className="rounded-full bg-purple-100 px-2.5 py-0.5 text-[11px] font-semibold text-purple-800">
                Ops Controlling Chat
              </span>
            )}
          </div>

          <div className="chat-surface flex-1 space-y-3 overflow-y-auto p-4 min-h-[340px] max-h-[500px]">
            {!latestConv || !latestConv.messages.length ? (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                Start AI outreach to begin messaging the customer.
              </div>
            ) : (
              latestConv.messages.map((m) => {
                const isCustomer = m.sender === 'customer';
                const isOps = m.sender === 'ops';
                return (
                  <div key={m.id} className={`flex ${isCustomer ? 'justify-start' : 'justify-end'}`}>
                    <div
                      className={`max-w-[82%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow-xs ${
                        isCustomer
                          ? 'bg-white text-slate-800 border border-slate-200 rounded-tl-sm'
                          : isOps
                          ? 'bg-purple-700 text-white rounded-tr-sm'
                          : 'bg-[#0f2354] text-white rounded-tr-sm'
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between gap-3 text-[10px] opacity-75">
                        <span className="font-semibold uppercase">
                          {isCustomer ? 'Customer' : isOps ? 'Ops Agent' : 'Rescue AI'}
                        </span>
                        <span>
                          {new Date(m.created_at).toLocaleTimeString('en-IN', {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </span>
                      </div>
                      <p className="whitespace-pre-wrap">{m.text}</p>
                      {m.intent && (
                        <p className="mt-1 text-[10px] opacity-65">intent: {m.intent}</p>
                      )}
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Ops reply box */}
          {!detail.opt_out && (
            <form onSubmit={handleSendOps} className="flex items-center gap-2 border-t border-slate-200 bg-white p-3">
              <input
                type="text"
                placeholder="Type an ops agent message (automatically enables human takeover)..."
                value={opsText}
                onChange={(e) => setOpsText(e.target.value)}
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-xs outline-none focus:border-purple-600 focus:ring-2 focus:ring-purple-100"
              />
              <button
                type="submit"
                disabled={busy || !opsText.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-purple-700 px-3.5 py-2 text-xs font-semibold text-white hover:bg-purple-800 disabled:opacity-50"
              >
                <Send className="h-3.5 w-3.5" /> Send as Ops
              </button>
            </form>
          )}
        </div>

        {/* Right Sidebar: Metadata & Event Timeline */}
        <div className="space-y-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Package className="h-4 w-4 text-indigo-600" /> Shipment Snapshot
            </h2>
            <dl className="mt-3 space-y-2 text-xs">
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Customer</dt>
                <dd className="font-medium text-slate-900">{detail.customer_name}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Phone (masked)</dt>
                <dd className="font-mono text-slate-800">{detail.customer_phone_masked}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Address (masked)</dt>
                <dd className="text-right font-medium text-slate-800">{detail.address_line1_masked}</dd>
              </div>
              {detail.address_landmark && (
                <div className="flex justify-between gap-2">
                  <dt className="text-slate-500">Landmark</dt>
                  <dd className="font-medium text-slate-800">{detail.address_landmark}</dd>
                </div>
              )}
              <div className="flex justify-between gap-2">
                <dt className="text-slate-500">Outcome</dt>
                <dd className="font-semibold text-slate-900">{detail.outcome_action || 'Pending'}</dd>
              </div>
              {detail.outcome_summary && (
                <div className="rounded-lg bg-slate-50 p-2 text-[11px] text-slate-700 border border-slate-100">
                  {detail.outcome_summary}
                </div>
              )}
            </dl>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <h2 className="mb-3 text-sm font-semibold text-slate-900">Per-Shipment Event Timeline</h2>
            <div className="max-h-[420px] overflow-y-auto pr-1">
              <Timeline events={detail.events} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
