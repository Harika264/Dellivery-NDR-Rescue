const STATUS_STYLES: Record<string, string> = {
  open: 'bg-slate-100 text-slate-700 border-slate-200',
  contacted: 'bg-blue-50 text-blue-700 border-blue-200',
  awaiting_confirmation: 'bg-amber-50 text-amber-800 border-amber-200',
  awaiting_ops: 'bg-orange-50 text-orange-800 border-orange-200',
  human_takeover: 'bg-purple-50 text-purple-800 border-purple-200',
  resolved: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  rto: 'bg-rose-50 text-rose-800 border-rose-200',
  opted_out: 'bg-zinc-100 text-zinc-700 border-zinc-300',
  closed_politely: 'bg-slate-100 text-slate-700 border-slate-300',
};

const STATUS_LABELS: Record<string, string> = {
  open: 'Open',
  contacted: 'Contacted',
  awaiting_confirmation: 'Confirming',
  awaiting_ops: 'Awaiting Ops',
  human_takeover: 'Human Takeover',
  resolved: 'Resolved',
  rto: 'RTO',
  opted_out: 'Opted Out',
  closed_politely: 'Closed Politely',
};

export function StatusBadge({ status }: { status: string }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200';
  const label = STATUS_LABELS[status] || status.replace(/_/g, ' ');
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap ${cls}`}>
      {label}
    </span>
  );
}

export function SourceBadge({ source }: { source: string }) {
  if (source === 'tms') {
    return (
      <span className="inline-flex items-center gap-1 rounded-md border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-800">
        <span className="h-1.5 w-1.5 rounded-full bg-indigo-600" />
        TMS Live
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
      <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
      Demo
    </span>
  );
}

export function ReasonLabel({ reason }: { reason: string }) {
  const map: Record<string, string> = {
    CUSTOMER_NOT_REACHABLE: 'Unreachable',
    ADDRESS_ISSUE: 'Address Issue',
    FUTURE_DELIVERY_REQUESTED: 'Future Delivery',
    CUSTOMER_REFUSED: 'Refused / Not Ordered',
    COD_NOT_READY: 'COD Not Ready',
  };
  return <span>{map[reason] || reason.replace(/_/g, ' ')}</span>;
}

export function LanguageBadge({ lang }: { lang?: string | null }) {
  const map: Record<string, string> = {
    en: 'EN',
    hi: 'HI',
    hinglish: 'Hinglish',
    ta: 'TA',
  };
  return (
    <span className="inline-flex items-center rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-700">
      {map[(lang || 'en').toLowerCase()] || (lang || 'EN').toUpperCase()}
    </span>
  );
}
