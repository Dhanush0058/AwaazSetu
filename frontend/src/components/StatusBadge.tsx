import React from 'react';
import { AlertTriangle, CheckCircle2, Clock, RefreshCw, ShieldAlert } from 'lucide-react';

interface StatusBadgeProps {
  status: string;
  isCriticalOverdue?: boolean;
}

const STATUS_STYLES: Record<string, string> = {
  Registered: 'bg-sky-100 text-sky-900 border-sky-400',
  Assigned: 'bg-indigo-100 text-indigo-900 border-indigo-400',
  'In Progress': 'bg-amber-100 text-amber-900 border-amber-500',
  Escalated: 'bg-red-100 text-red-900 border-red-500',
  'Resolved by Authority': 'bg-emerald-100 text-emerald-900 border-emerald-500',
  'Confirmed by Citizen': 'bg-green-200 text-green-950 border-green-600',
  Reopened: 'bg-orange-100 text-orange-950 border-orange-500',
};

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, isCriticalOverdue }) => {
  const style = STATUS_STYLES[status] || 'bg-slate-100 text-slate-900 border-slate-400';

  const Icon =
    status === 'Escalated'
      ? AlertTriangle
      : status === 'Resolved by Authority' || status === 'Confirmed by Citizen'
      ? CheckCircle2
      : status === 'Reopened'
      ? RefreshCw
      : Clock;

  return (
    <div className="inline-flex flex-wrap items-center gap-1.5">
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border-2 px-3 py-1 text-xs font-bold tracking-wide ${style}`}
      >
        <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{status}</span>
      </span>
      {isCriticalOverdue && (
        <span className="inline-flex items-center gap-1 rounded-full border-2 border-red-800 bg-red-700 px-2.5 py-1 text-xs font-extrabold text-white">
          <ShieldAlert className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span>Critical Overdue</span>
        </span>
      )}
    </div>
  );
};
