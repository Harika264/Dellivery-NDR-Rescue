import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Search, Filter, ChevronRight, RefreshCw } from 'lucide-react';
import { api } from '../api';
import type { ShipmentSummary } from '../types';
import { LanguageBadge, ReasonLabel, SourceBadge, StatusBadge } from '../components/StatusBadge';

export function ShipmentsPage() {
  const [searchParams] = useSearchParams();
  const [items, setItems] = useState<ShipmentSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState('');
  const [reason, setReason] = useState('');
  const [status, setStatus] = useState(searchParams.get('status') || '');
  const [source, setSource] = useState('');
  const [language, setLanguage] = useState('');
  const [outcome, setOutcome] = useState('');
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    try {
      const res = await api.shipments({
        search: search.trim() || undefined,
        reason_code: reason || undefined,
        status: status || undefined,
        data_source: source || undefined,
        language: language || undefined,
        outcome: outcome || undefined,
        per_page: 50,
      });
      setItems(res.items);
      setTotal(res.total);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    const t = setTimeout(() => void load(), 150);
    return () => clearTimeout(t);
  }, [search, reason, status, source, language, outcome]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">NDR Shipments Queue</h1>
          <p className="mt-1 text-sm text-slate-500">
            Search by AWB, filter by NDR reason or workflow status, inspect conversation transcripts, or take over.
          </p>
        </div>
        <button
          onClick={() => void load()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Filters bar */}
      <div className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs md:grid-cols-3">
        <div className="relative md:col-span-1">
          <Search className="absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            placeholder="Search AWB, brand, city..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full rounded-lg border border-slate-300 py-2 pr-3 pl-9 text-xs outline-none focus:border-indigo-600 focus:ring-2 focus:ring-indigo-100"
          />
        </div>
        <div className="relative">
          <Filter className="absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <select
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pr-3 pl-8 text-xs outline-none focus:border-indigo-600"
          >
            <option value="">All NDR Reasons</option>
            <option value="CUSTOMER_NOT_REACHABLE">Customer Unreachable</option>
            <option value="ADDRESS_ISSUE">Address Issue</option>
            <option value="COD_NOT_READY">COD Not Ready</option>
            <option value="CUSTOMER_REFUSED">Refused / Not Ordered</option>
            <option value="FUTURE_DELIVERY_REQUESTED">Future Delivery</option>
          </select>
        </div>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs outline-none focus:border-indigo-600"
        >
          <option value="">All Statuses</option>
          <option value="open">Open</option>
          <option value="contacted">Contacted</option>
          <option value="awaiting_confirmation">Confirming</option>
          <option value="awaiting_ops">Awaiting Ops</option>
          <option value="human_takeover">Human Takeover</option>
          <option value="resolved">Resolved</option>
          <option value="rto">RTO</option>
          <option value="opted_out">Opted Out</option>
          <option value="closed_politely">Closed Politely</option>
        </select>
        <select
          value={source}
          onChange={(e) => setSource(e.target.value)}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs outline-none focus:border-indigo-600"
        >
          <option value="">All Data Sources</option>
          <option value="tms">TMS Live Only</option>
          <option value="demo">Demo Seed Only</option>
        </select>
        <select aria-label="Language" value={language} onChange={(e) => setLanguage(e.target.value)}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs">
          <option value="">All Languages</option>
          <option value="en">English</option>
          <option value="hi">Hindi</option>
          <option value="hinglish">Hinglish</option>
          <option value="ta">Tamil</option>
        </select>
        <select aria-label="Outcome" value={outcome} onChange={(e) => setOutcome(e.target.value)}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs">
          <option value="">All Outcomes</option>
          <option value="reattempt">Re-attempt</option>
          <option value="address_update">Address corrected</option>
          <option value="prepaid">Prepaid</option>
          <option value="rto">RTO</option>
          <option value="opt_out">Opted out</option>
          <option value="close_politely">Closed politely</option>
        </select>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5 text-xs text-slate-500">
          <span>Showing {items.length} of {total} shipments</span>
          <span className="text-[11px]">Phone numbers masked per privacy policy</span>
        </div>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-100 text-left text-xs">
            <thead className="bg-slate-50/80 font-semibold text-slate-600 uppercase tracking-wide text-[11px]">
              <tr>
                <th className="px-4 py-3">AWB & Source</th>
                <th className="px-4 py-3">Brand / City</th>
                <th className="px-4 py-3">NDR Reason</th>
                <th className="px-4 py-3">COD</th>
                <th className="px-4 py-3">Language</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Messages</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && !items.length ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-slate-500">
                    Loading shipments...
                  </td>
                </tr>
              ) : !items.length ? (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-slate-500">
                    No shipments match your filters.
                  </td>
                </tr>
              ) : (
                items.map((s) => (
                  <tr key={s.awb} className="hover:bg-slate-50/70 transition">
                    <td className="px-4 py-3">
                      <Link to={`/shipments/${encodeURIComponent(s.awb)}`} className="font-semibold text-indigo-700 hover:underline">
                        {s.awb}
                      </Link>
                      <div className="mt-1">
                        <SourceBadge source={s.data_source} />
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{s.brand}</div>
                      <div className="text-[11px] text-slate-500">
                        {s.address_city || '—'} • {s.customer_phone_masked}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-800">
                        <ReasonLabel reason={s.reason_code} />
                      </div>
                      <div className="text-[11px] text-slate-500 max-w-[200px] truncate">{s.courier_remark || '—'}</div>
                    </td>
                    <td className="px-4 py-3 font-medium text-slate-800">
                      ₹{Math.round(s.cod_amount)}
                      <span className="ml-1 text-[10px] text-slate-400">{s.payment_mode}</span>
                    </td>
                    <td className="px-4 py-3">
                      <LanguageBadge lang={s.latest_language || s.preferred_language} />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={s.status} />
                    </td>
                    <td className="px-4 py-3 text-slate-600">{s.message_count}</td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/shipments/${encodeURIComponent(s.awb)}`}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:border-indigo-300 hover:text-indigo-700"
                      >
                        Inspect <ChevronRight className="h-3.5 w-3.5" />
                      </Link>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
