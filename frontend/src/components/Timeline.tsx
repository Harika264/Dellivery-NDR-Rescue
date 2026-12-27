import { CheckCircle2, AlertTriangle, MessageSquare, ShieldBan, UserCog, RefreshCw, Circle } from 'lucide-react';
import type { ShipmentEvent } from '../types';

function iconFor(type: string) {
  if (type.includes('reattempt') || type.includes('address') || type.includes('prepaid')) {
    return <CheckCircle2 className="h-4 w-4 text-emerald-600" />;
  }
  if (type.includes('opt_out') || type.includes('opted_out')) {
    return <ShieldBan className="h-4 w-4 text-zinc-600" />;
  }
  if (type.includes('takeover') || type.includes('ops_')) {
    return <UserCog className="h-4 w-4 text-purple-600" />;
  }
  if (type.includes('reject') || type.includes('fail') || type.includes('rto') || type.includes('promise')) {
    return <AlertTriangle className="h-4 w-4 text-amber-600" />;
  }
  if (type.includes('conversation') || type.includes('reminder')) {
    return <MessageSquare className="h-4 w-4 text-indigo-600" />;
  }
  if (type.includes('sync') || type.includes('webhook')) {
    return <RefreshCw className="h-4 w-4 text-blue-600" />;
  }
  return <Circle className="h-3.5 w-3.5 text-slate-400" />;
}

export function Timeline({ events }: { events: ShipmentEvent[] }) {
  if (!events.length) {
    return <p className="text-sm text-slate-500">No events recorded yet.</p>;
  }
  return (
    <ol className="relative space-y-4 border-l border-slate-200 pl-5">
      {events.map((ev) => (
        <li key={ev.id} className="relative">
          <span className="absolute -left-[29px] flex h-6 w-6 items-center justify-center rounded-full border border-slate-200 bg-white">
            {iconFor(ev.event_type)}
          </span>
          <div className="rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-800">{ev.event_type.replace(/_/g, ' ')}</span>
              <span className="text-[11px] text-slate-500">
                {new Date(ev.created_at).toLocaleString('en-IN', {
                  day: '2-digit',
                  month: 'short',
                  hour: '2-digit',
                  minute: '2-digit',
                })}
              </span>
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-700">{ev.summary}</p>
            <p className="mt-1 text-[10px] font-medium tracking-wide text-slate-400 uppercase">Actor: {ev.actor}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
