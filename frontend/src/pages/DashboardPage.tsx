import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  CartesianGrid,
} from 'recharts';
import {
  MessageSquare,
  CheckCircle2,
  TrendingUp,
  Clock,
  IndianRupee,
  RefreshCw,
  ArrowUpRight,
  AlertCircle,
} from 'lucide-react';
import { api, getStoredUser } from '../api';
import type { Metrics } from '../types';
import { MetricCard } from '../components/MetricCard';

const CHART_COLORS = ['#4338ca', '#0ea5e9', '#10b981', '#f59e0b', '#e11d48', '#6366f1', '#64748b'];

function prettify(name: string) {
  return name
    .replace(/_/g, ' ')
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function DashboardPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [sourceFilter, setSourceFilter] = useState<string>('');
  const [health, setHealth] = useState<{ tms_configured: boolean; gemini_configured: boolean; eval_endpoints_enabled: boolean } | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncBanner, setSyncBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [loading, setLoading] = useState(true);

  async function load(src = sourceFilter) {
    setLoading(true);
    try {
      const [m, h] = await Promise.all([api.metrics(src || undefined), api.health()]);
      setMetrics(m);
      setHealth(h);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(sourceFilter);
  }, [sourceFilter]);

  async function handleSync() {
    setSyncing(true);
    setSyncBanner(null);
    try {
      const res = await api.syncTms(2);
      setSyncBanner({ type: 'ok', text: res.message });
      await load(sourceFilter);
    } catch (err) {
      setSyncBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'TMS sync failed',
      });
    } finally {
      setSyncing(false);
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">NDR Rescue Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            Live metrics, rescue conversion, resolution time, and AI cost per rescued shipment.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 outline-none focus:border-indigo-600"
          >
            <option value="">All Sources (Demo + TMS)</option>
            <option value="tms">TMS Live Only</option>
            <option value="demo">Demo Seed Only</option>
          </select>
          {getStoredUser()?.role === 'admin' && (
          <button
            onClick={handleSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-700 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-800 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} />
            {syncing ? 'Syncing TMS...' : 'Sync Open NDRs'}
          </button>
          )}
        </div>
      </div>

      {/* Environment status pills */}
      {health && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs">
          <span className="font-semibold text-slate-600">Runtime Status:</span>
          <span className={`rounded-full px-2.5 py-0.5 font-medium ${health.tms_configured ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'}`}>
            TMS Key: {health.tms_configured ? 'Configured' : 'Not set (showing demo data)'}
          </span>
          <span className={`rounded-full px-2.5 py-0.5 font-medium ${health.gemini_configured ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-700'}`}>
            Gemini API: {health.gemini_configured ? 'Active (PII-masked)' : 'Hybrid Deterministic Mode'}
          </span>
          <span className={`rounded-full px-2.5 py-0.5 font-medium ${health.eval_endpoints_enabled ? 'bg-indigo-50 text-indigo-700' : 'bg-slate-100 text-slate-600'}`}>
            Eval API: {health.eval_endpoints_enabled ? 'Enabled' : 'Disabled'}
          </span>
        </div>
      )}

      {syncBanner && (
        <div
          className={`flex items-center gap-2 rounded-xl border px-4 py-3 text-xs font-medium ${
            syncBanner.type === 'ok'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-amber-200 bg-amber-50 text-amber-900'
          }`}
        >
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{syncBanner.text}</span>
        </div>
      )}

      {loading || !metrics ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-28 animate-pulse rounded-xl border border-slate-200 bg-white" />
          ))}
        </div>
      ) : (
        <>
          {/* KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            <MetricCard
              label="Contacted"
              value={metrics.contacted_count}
              sublabel={`${metrics.contact_rate_percentage}% of ${metrics.total_shipments} NDRs`}
              icon={<MessageSquare className="h-5 w-5" />}
              accent="indigo"
            />
            <MetricCard
              label="Resolved"
              value={metrics.resolved_count}
              sublabel={`${metrics.rescued_count} rescued • ${metrics.rto_count} RTO`}
              icon={<CheckCircle2 className="h-5 w-5" />}
              accent="emerald"
            />
            <MetricCard
              label="Rescued %"
              value={`${metrics.rescued_percentage}%`}
              sublabel="Re-attempt / address / prepaid"
              icon={<TrendingUp className="h-5 w-5" />}
              accent="indigo"
            />
            <MetricCard
              label="Avg Time to Resolve"
              value={metrics.avg_time_to_resolve_minutes != null ? `${metrics.avg_time_to_resolve_minutes}m` : '—'}
              sublabel={metrics.median_time_to_resolve_minutes != null ? `Median: ${metrics.median_time_to_resolve_minutes}m (goal <120m)` : 'No timed resolutions yet'}
              icon={<Clock className="h-5 w-5" />}
              accent="amber"
            />
            <MetricCard
              label="AI Cost / Rescued"
              value={metrics.cost_per_rescued_inr != null ? `₹${metrics.cost_per_rescued_inr.toFixed(2)}` : '₹0.00'}
              sublabel={`Target < ₹10 • Total ₹${metrics.total_ai_cost_inr.toFixed(2)}`}
              icon={<IndianRupee className="h-5 w-5" />}
              accent="navy"
            />
          </div>

          {/* Attention Strip */}
          <div className="grid gap-4 md:grid-cols-3">
            <div className="flex items-center justify-between rounded-xl border border-orange-200 bg-orange-50/70 px-4 py-3">
              <div>
                <p className="text-xs font-semibold text-orange-900">Awaiting Ops (Post-Reminder)</p>
                <p className="text-xl font-bold text-orange-950">{metrics.awaiting_ops_count}</p>
              </div>
              <Link to="/shipments?status=awaiting_ops" className="inline-flex items-center gap-1 text-xs font-semibold text-orange-800 hover:underline">
                View <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-purple-200 bg-purple-50/70 px-4 py-3">
              <div>
                <p className="text-xs font-semibold text-purple-900">Active Human Takeover</p>
                <p className="text-xl font-bold text-purple-950">{metrics.human_takeover_count}</p>
              </div>
              <Link to="/shipments?status=human_takeover" className="inline-flex items-center gap-1 text-xs font-semibold text-purple-800 hover:underline">
                View <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3">
              <div>
                <p className="text-xs font-semibold text-slate-600">Data Source Split</p>
                <p className="text-sm font-bold text-slate-900 mt-1">
                  {metrics.tms_shipments} TMS Live <span className="text-slate-300 mx-1">|</span> {metrics.demo_shipments} Demo
                </p>
              </div>
              <Link to="/shipments" className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline">
                Queue <ArrowUpRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">NDRs by Reason Code</h2>
              <p className="text-xs text-slate-500">Distribution of first-attempt failure reasons</p>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={metrics.by_reason.map((d) => ({ ...d, label: prettify(d.name) }))}
                    layout="vertical"
                    margin={{ left: 20, right: 20 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
                    <XAxis type="number" tick={{ fontSize: 11, fill: '#64748b' }} allowDecimals={false} />
                    <YAxis dataKey="label" type="category" width={135} tick={{ fontSize: 11, fill: '#334155' }} />
                    <Tooltip />
                    <Bar dataKey="value" name="Shipments" fill="#4338ca" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">Outcome Distribution</h2>
              <p className="text-xs text-slate-500">Rescued outcomes vs RTO, opt-outs, and open cases</p>
              <div className="mt-4 grid h-64 grid-cols-1 items-center gap-4 sm:grid-cols-2">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={metrics.by_outcome.map((d) => ({ ...d, label: prettify(d.name) }))}
                      dataKey="value"
                      nameKey="label"
                      innerRadius={52}
                      outerRadius={84}
                      paddingAngle={2}
                    >
                      {metrics.by_outcome.map((_, idx) => (
                        <Cell key={idx} fill={CHART_COLORS[idx % CHART_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
                <ul className="space-y-2 text-xs">
                  {metrics.by_outcome.map((d, idx) => (
                    <li key={d.name} className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2 text-slate-700">
                        <span
                          className="h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: CHART_COLORS[idx % CHART_COLORS.length] }}
                        />
                        {prettify(d.name)}
                      </span>
                      <span className="font-semibold text-slate-900">{d.value}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>

          {/* Language & AI Engine Breakdown */}
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <h2 className="text-sm font-semibold text-slate-900">Conversations by Language</h2>
              <div className="mt-4 h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={metrics.by_language.map((d) => ({ ...d, label: d.name.toUpperCase() }))}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#334155' }} />
                    <YAxis tick={{ fontSize: 11, fill: '#64748b' }} allowDecimals={false} />
                    <Tooltip />
                    <Bar dataKey="value" name="Conversations" fill="#0ea5e9" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs flex flex-col justify-between">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">Hybrid AI Cost & Policy Telemetry</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Deterministic policy gates handle STOP, abuse, discount refusal, and slot/pincode validation at zero token cost before masked Gemini fallback.
                </p>
              </div>
              <div className="mt-4 grid grid-cols-2 gap-3">
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-medium text-slate-500 uppercase">Deterministic Turns</p>
                  <p className="mt-1 text-xl font-bold text-slate-900">{metrics.ai_calls_deterministic}</p>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-medium text-slate-500 uppercase">Gemini API Turns</p>
                  <p className="mt-1 text-xl font-bold text-indigo-700">{metrics.ai_calls_gemini}</p>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-medium text-slate-500 uppercase">STOP Opt-Outs</p>
                  <p className="mt-1 text-xl font-bold text-slate-900">{metrics.opted_out_count}</p>
                </div>
                <div className="rounded-lg border border-slate-100 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-medium text-slate-500 uppercase">Open NDR Queue</p>
                  <p className="mt-1 text-xl font-bold text-amber-700">{metrics.open_count}</p>
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
