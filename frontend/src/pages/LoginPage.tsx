import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ShieldCheck, ArrowRight, MessageSquareText, Lock } from 'lucide-react';
import { api, setAuth } from '../api';
import type { User } from '../types';

interface LoginPageProps {
  onLogin: (user: User) => void;
}

export function LoginPage({ onLogin }: LoginPageProps) {
  const [email, setEmail] = useState('ops@dellivery.demo');
  const [password, setPassword] = useState('ChangeMeOps!2026');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const res = await api.login(email, password);
      setAuth(res.access_token, res.user);
      onLogin(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#f4f6fb] lg:grid lg:grid-cols-2">
      {/* Left Brand Panel */}
      <div className="hidden flex-col justify-between bg-[#0c1631] p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-sm font-bold shadow-sm">
            DR
          </div>
          <div>
            <p className="text-base font-semibold tracking-tight">Dellivery NDR Rescue</p>
            <p className="text-xs text-slate-400">India AI Open Round 2 — FDE Build</p>
          </div>
        </div>

        <div className="max-w-md space-y-5">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-200">
            <ShieldCheck className="h-3.5 w-3.5" />
            Idempotent TMS • PII-Masked AI • 4 Languages
          </span>
          <h1 className="text-3xl font-bold leading-tight tracking-tight">
            Rescue failed COD deliveries before they become RTO losses.
          </h1>
          <p className="text-sm leading-relaxed text-slate-300">
            Reach every NDR customer in English, Hindi, Hinglish, or Tamil, validate pincodes and slots in real time, write outcomes idempotently to the Dellivery TMS, and take over any conversation instantly.
          </p>
          <div className="grid grid-cols-3 gap-3 pt-2">
            <div className="rounded-lg border border-white/10 bg-white/5 p-3">
              <p className="text-xl font-bold text-white">~18%</p>
              <p className="text-[11px] text-slate-400">First-attempt COD fails</p>
            </div>
            <div className="rounded-lg border border-white/10 bg-white/5 p-3">
              <p className="text-xl font-bold text-emerald-300">&lt; ₹10</p>
              <p className="text-[11px] text-slate-400">Target AI cost/rescue</p>
            </div>
            <div className="rounded-lg border border-white/10 bg-white/5 p-3">
              <p className="text-xl font-bold text-indigo-300">30 rpm</p>
              <p className="text-[11px] text-slate-400">TMS rate-limit safe</p>
            </div>
          </div>
        </div>

        <p className="text-xs text-slate-500">
          Demo data is clearly tagged and isolated from live Dellivery TMS sandbox records.
        </p>
      </div>

      {/* Right Sign-In Form */}
      <div className="flex flex-col items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
          <div className="mb-6 flex items-center gap-3 lg:hidden">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-xs font-bold text-white">
              DR
            </div>
            <span className="text-base font-semibold text-slate-900">Dellivery NDR Rescue</span>
          </div>

          <h2 className="text-xl font-bold text-slate-900">Sign in to Operations Console</h2>
          <p className="mt-1 text-sm text-slate-500">Monitor live NDRs, rescue metrics, and human takeovers.</p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">Email address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 outline-none transition focus:border-indigo-600 focus:ring-2 focus:ring-indigo-100"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">Password</label>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 outline-none transition focus:border-indigo-600 focus:ring-2 focus:ring-indigo-100"
              />
            </div>

            {error && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-800 disabled:opacity-60"
            >
              <Lock className="h-4 w-4" />
              {loading ? 'Signing in...' : 'Sign in'}
              <ArrowRight className="h-4 w-4" />
            </button>
          </form>

          {/* Test login quick-fill */}
          <div className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
            <p className="text-[11px] font-semibold tracking-wide text-slate-500 uppercase">Demo Credentials</p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => {
                  setEmail('ops@dellivery.demo');
                  setPassword('ChangeMeOps!2026');
                }}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left text-[11px] hover:border-indigo-300"
              >
                <span className="block font-semibold text-slate-800">Ops Head (Admin)</span>
                <span className="text-slate-500">ops@dellivery.demo</span>
              </button>
              <button
                type="button"
                onClick={() => {
                  setEmail('desk@dellivery.demo');
                  setPassword('ChangeMeDesk!2026');
                }}
                className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left text-[11px] hover:border-indigo-300"
              >
                <span className="block font-semibold text-slate-800">Desk Lead (Agent)</span>
                <span className="text-slate-500">desk@dellivery.demo</span>
              </button>
            </div>
          </div>

          <div className="mt-5 border-t border-slate-100 pt-4 text-center">
            <Link
              to="/chat"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-700 hover:text-indigo-900"
            >
              <MessageSquareText className="h-4 w-4" />
              Open standalone Customer Rescue Chat
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
