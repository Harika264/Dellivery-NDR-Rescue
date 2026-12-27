import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api';
import type { Metrics, Performance } from '../types';

const card = 'rounded-xl border border-slate-200 bg-white p-4';

function Section({ title, rows }: { title: string; rows: Performance[] }) {
  return (
    <section className={card}>
      <h2 className="mb-3 text-sm font-semibold text-slate-900">{title}</h2>
      {!rows.length ? (
        <p className="py-6 text-center text-sm text-slate-500">No data yet.</p>
      ) : (
        <>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={rows}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="contacted" name="Contacted" fill="#4f46e5" />
                <Bar dataKey="rescued" name="Rescued" fill="#059669" />
                <Bar dataKey="rto" name="RTO" fill="#e11d48" />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-slate-500">
                <tr>{['Group', 'NDRs', 'Contacted', 'Rescued', 'RTO', 'Rescue %'].map((h) => <th key={h} className="py-1 pr-3">{h}</th>)}</tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.name} className="border-t border-slate-100">
                    <td className="py-1.5 pr-3 font-medium">{r.name}</td>
                    <td>{r.total}</td><td>{r.contacted}</td><td>{r.rescued}</td><td>{r.rto}</td><td>{r.rescue_percentage}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </section>
  );
}

export function AnalyticsPage() {
  const [source, setSource] = useState('');
  const [m, setM] = useState<Metrics | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    setError('');
    api.metrics(source || undefined).then(setM).catch((e: Error) => setError(e.message));
  }, [source]);

  if (error) return <p className="rounded-lg bg-rose-50 p-4 text-sm text-rose-700">{error}</p>;
  if (!m) return <p className="p-6 text-sm text-slate-500">Loading analytics...</p>;

  const money = (v: number | null) => (v === null ? '—' : `₹${v.toFixed(4)}`);
  const stats: Array<[string, string]> = [
    ['Contact rate', `${m.contact_rate_percentage}%`],
    ['Resolution rate', `${m.resolution_rate_percentage}%`],
    ['Rescue rate', `${m.rescued_percentage}%`],
    ['RTO rate', `${m.rto_rate_percentage}%`],
    ['Median time to resolve', m.median_time_to_resolve_minutes === null ? '—' : `${m.median_time_to_resolve_minutes} min`],
    ['AI cost per conversation', money(m.ai_cost_per_conversation_inr)],
    ['AI cost per rescue', money(m.cost_per_rescued_inr)],
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics</h1>
          <p className="text-sm text-slate-500">Demo figures come from replayed pilot-pack conversations, not live customers.</p>
        </div>
        <select aria-label="Data source" value={source} onChange={(e) => setSource(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs">
          <option value="">All data</option>
          <option value="tms">TMS only</option>
          <option value="demo">Demo only</option>
        </select>
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {stats.map(([label, value]) => (
          <div key={label} className={card}>
            <p className="text-xs text-slate-500">{label}</p>
            <p className="mt-1 text-xl font-bold text-slate-900">{value}</p>
          </div>
        ))}
      </div>
      <Section title="Performance by language" rows={m.performance_by_language} />
      <Section title="Performance by NDR reason" rows={m.performance_by_reason} />
    </div>
  );
}
