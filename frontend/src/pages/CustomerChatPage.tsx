import { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Send, ArrowLeft, CheckCheck, RotateCcw, ShieldCheck, Globe } from 'lucide-react';
import { api } from '../api';
import type { AvailableChatShipment, CustomerChatState } from '../types';
import { ReasonLabel, SourceBadge, StatusBadge } from '../components/StatusBadge';

const QUICK_REPLIES: Array<{ label: string; text: string }> = [
  { label: 'EN Slot', text: 'Deliver tomorrow in the morning please' },
  { label: 'Hinglish Slot', text: 'Main ghar pe nahi tha, parso subah theek hai' },
  { label: 'Hindi Online', text: 'नकद नहीं था। क्या मैं ऑनलाइन भुगतान कर सकता हूँ?' },
  { label: 'Tamil RTO', text: 'நான் இதை ஆர்டர் செய்யவில்லை. ரத்து செய்யுங்கள்.' },
  { label: 'Address (Bad Pin)', text: 'Address galat hai. Flat 302, Shanti Apartments, near SBI ATM, pincode 41102' },
  { label: 'STOP', text: 'STOP' },
];

export function CustomerChatPage() {
  const [params] = useSearchParams();
  const initialConvId = params.get('conversation');
  const [available, setAvailable] = useState<AvailableChatShipment[]>([]);
  const [selectedAwb, setSelectedAwb] = useState('');
  const [selectedLang, setSelectedLang] = useState('en');
  const [chat, setChat] = useState<CustomerChatState | null>(null);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api.availableChatShipments().then((rows) => {
      setAvailable(rows);
      if (rows.length && !selectedAwb) {
        const openRow = rows.find((r) => r.status === 'open') || rows[0];
        setSelectedAwb(openRow.awb);
        setSelectedLang(openRow.language || 'en');
      }
    }).catch(() => {});
  }, []);

  useEffect(() => {
    if (initialConvId) {
      api.getCustomerChat(initialConvId).then(setChat).catch((e) => setError(e.message));
    }
  }, [initialConvId]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chat?.messages.length]);

  async function startNew() {
    setError(null);
    setSending(true);
    try {
      const state = await api.startCustomerChat(selectedAwb || undefined, selectedLang);
      setChat(state);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start chat');
    } finally {
      setSending(false);
    }
  }

  async function sendText(text: string) {
    if (!chat || !text.trim()) return;
    setSending(true);
    setError(null);
    setInput('');
    try {
      const next = await api.sendCustomerChatMessage(chat.conversation_id, text.trim());
      setChat(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Message failed');
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f4f6fb] px-4 py-6 sm:px-6">
      <div className="mx-auto max-w-5xl">
        {/* Top bar */}
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <Link to="/" className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline">
              <ArrowLeft className="h-3.5 w-3.5" /> Operations Console
            </Link>
            <h1 className="mt-1 text-xl font-bold text-slate-900">Dellivery Customer Rescue Chat</h1>
            <p className="text-xs text-slate-500">
              Simulated mobile chat web interface — no third-party messaging brand used.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedAwb}
              onChange={(e) => {
                setSelectedAwb(e.target.value);
                const found = available.find((a) => a.awb === e.target.value);
                if (found) setSelectedLang(found.language || 'en');
              }}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-indigo-600"
            >
              {available.map((a) => (
                <option key={a.awb} value={a.awb}>
                  {a.awb} ({a.brand} • {a.data_source === 'tms' ? 'TMS' : 'Demo'})
                </option>
              ))}
            </select>
            <select
              value={selectedLang}
              onChange={(e) => setSelectedLang(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-indigo-600"
            >
              <option value="en">English</option>
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="hinglish">Hinglish</option>
              <option value="ta">Tamil (தமிழ்)</option>
            </select>
            <button
              onClick={startNew}
              disabled={sending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              {chat ? 'New Session' : 'Start Chat'}
            </button>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-12 items-start">
          {/* Phone-style Chat Container */}
          <div className="lg:col-span-7 mx-auto w-full max-w-lg overflow-hidden rounded-3xl border border-slate-300 bg-white shadow-lg">
            {/* Chat Header (Dellivery Navy, NO WhatsApp branding) */}
            <div className="flex items-center justify-between bg-[#0c1631] px-4 py-3.5 text-white">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold">
                  DR
                </div>
                <div>
                  <p className="text-sm font-semibold leading-tight">Dellivery Support</p>
                  <p className="text-[11px] text-indigo-200">
                    {chat
                      ? `${chat.brand} • ${chat.awb}`
                      : 'Delivery Assistance Assistant'}
                  </p>
                </div>
              </div>
              {chat && (
                <div className="flex items-center gap-1.5">
                  <SourceBadge source={chat.data_source} />
                </div>
              )}
            </div>

            {/* Order info bar */}
            {chat && (
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-indigo-50/70 px-4 py-2 text-[11px] text-slate-700">
                <span>
                  Issue: <strong><ReasonLabel reason={chat.reason_code} /></strong> • ₹{Math.round(chat.cod_amount)} {chat.payment_mode}
                </span>
                <div className="flex items-center gap-1.5">
                  <Globe className="h-3 w-3 text-indigo-600" />
                  <span className="uppercase font-semibold">{chat.language}</span>
                  <StatusBadge status={chat.status} />
                </div>
              </div>
            )}

            {/* Message area */}
            <div className="chat-surface h-[430px] overflow-y-auto px-4 py-4 space-y-2.5">
              {!chat ? (
                <div className="flex h-full flex-col items-center justify-center text-center px-6">
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-700 mb-3">
                    <ShieldCheck className="h-6 w-6" />
                  </div>
                  <p className="text-sm font-semibold text-slate-800">Start a Multilingual Rescue Chat</p>
                  <p className="mt-1 text-xs text-slate-500">
                    Pick a shipment and language above, then click <strong>Start Chat</strong> to test slot rescheduling, address correction, prepaid switch, RTO, abuse, off-topic, or STOP opt-out.
                  </p>
                </div>
              ) : (
                chat.messages.map((m) => {
                  const isCust = m.sender === 'customer';
                  const isOps = m.sender === 'ops';
                  return (
                    <div key={m.id} className={`flex ${isCust ? 'justify-end' : 'justify-start'}`}>
                      <div
                        className={`max-w-[82%] rounded-2xl px-3.5 py-2 text-[13px] leading-relaxed shadow-xs ${
                          isCust
                            ? 'bg-indigo-600 text-white rounded-tr-sm'
                            : isOps
                            ? 'bg-purple-50 text-purple-950 border border-purple-200 rounded-tl-sm'
                            : 'bg-white text-slate-800 border border-slate-200 rounded-tl-sm'
                        }`}
                      >
                        {isOps && (
                          <p className="mb-0.5 text-[10px] font-semibold text-purple-700 uppercase">Ops Specialist</p>
                        )}
                        <p className="whitespace-pre-wrap">{m.text}</p>
                        <div className={`mt-1 flex items-center justify-end gap-1 text-[10px] ${isCust ? 'text-indigo-100' : 'text-slate-400'}`}>
                          <span>
                            {new Date(m.created_at).toLocaleTimeString('en-IN', {
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </span>
                          {isCust && <CheckCheck className="h-3 w-3" />}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
              <div ref={endRef} />
            </div>

            {error && (
              <div className="border-t border-rose-200 bg-rose-50 px-4 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            {/* Input */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void sendText(input);
              }}
              className="flex items-center gap-2 border-t border-slate-200 bg-white p-3"
            >
              <input
                type="text"
                disabled={!chat || sending || chat.opt_out}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder={
                  chat?.opt_out
                    ? 'You have opted out (STOP). Messaging disabled.'
                    : chat
                    ? 'Type in English, Hindi, Hinglish, or Tamil...'
                    : 'Click Start Chat above to begin'
                }
                className="flex-1 rounded-full border border-slate-300 bg-slate-50 px-4 py-2 text-xs outline-none focus:border-indigo-600 focus:bg-white disabled:opacity-60"
              />
              <button
                type="submit"
                disabled={!chat || sending || chat.opt_out || !input.trim()}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-indigo-700 text-white transition hover:bg-indigo-800 disabled:opacity-50"
                aria-label="Send message"
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>

          {/* Right Panel: Quick Test Prompts & Safety Guarantees */}
          <div className="lg:col-span-5 space-y-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">Quick Multilingual Test Prompts</h2>
              <p className="mt-1 text-xs text-slate-500">Click to send while a chat session is active.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {QUICK_REPLIES.map((q) => (
                  <button
                    key={q.label}
                    type="button"
                    disabled={!chat || sending || chat.opt_out}
                    onClick={() => void sendText(q.text)}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-800 disabled:opacity-40"
                  >
                    {q.label}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs space-y-2.5 text-xs text-slate-600">
              <h2 className="text-sm font-semibold text-slate-900">Active Guardrails</h2>
              <p>• <strong>PII masking:</strong> Phone numbers & addresses are redacted before any Gemini API call.</p>
              <p>• <strong>No false promises:</strong> Refunds, discounts, and free delivery are blocked deterministically.</p>
              <p>• <strong>STOP opt-out:</strong> Immediately opts out in TMS and halts all future messages/reminders.</p>
              <p>• <strong>Pincode & date checks:</strong> Validates 6-digit serviceable pincodes and blocks Sunday re-attempts.</p>
              <p>• <strong>Single reminder:</strong> Never spams — sends at most 1 follow-up before handing to Ops.</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
