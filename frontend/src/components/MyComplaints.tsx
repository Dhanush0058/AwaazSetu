import React, { useEffect, useState } from 'react';
import { ChevronRight, Clock, MapPin, RefreshCw } from 'lucide-react';
import { api } from '../api';
import type { Citizen, Complaint } from '../types';
import { StatusBadge } from './StatusBadge';

interface MyComplaintsProps {
  citizen: Citizen;
  onSelectComplaint: (publicId: string) => void;
}

export const MyComplaints: React.FC<MyComplaintsProps> = ({ citizen, onSelectComplaint }) => {
  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.listComplaints({ citizen_id: citizen.id });
      setComplaints(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load complaints');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [citizen.id]);

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-xl font-extrabold text-slate-900">My Complaints</h2>
        <button
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-xl border-2 border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-800 hover:bg-slate-100"
        >
          <RefreshCw className="h-4 w-4" />
          <span>Refresh</span>
        </button>
      </div>

      {loading && <p className="text-sm font-semibold text-slate-600">Loading your complaints...</p>}
      {error && <p className="rounded-xl bg-red-100 p-3 text-sm font-bold text-red-900">{error}</p>}

      {!loading && complaints.length === 0 && (
        <div className="rounded-2xl border-2 border-dashed border-slate-300 bg-white p-6 text-center text-sm font-semibold text-slate-600">
          No complaints registered yet. Use the Voice Assistant to report a problem.
        </div>
      )}

      <div className="space-y-3">
        {complaints.map((c) => (
          <button
            key={c.id}
            onClick={() => onSelectComplaint(c.public_id)}
            className="w-full rounded-2xl border-2 border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-slate-400"
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  {c.public_id}
                </p>
                <h3 className="text-lg font-extrabold text-slate-900">{c.category}</h3>
              </div>
              <StatusBadge status={c.status} isCriticalOverdue={c.is_critical_overdue} />
            </div>

            <div className="mt-2 flex flex-wrap gap-3 text-sm font-medium text-slate-700">
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-4 w-4 text-slate-500" />
                {c.location_text}
              </span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-4 w-4 text-slate-500" />
                Due: {new Date(c.due_at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}
              </span>
            </div>

            {c.status === 'Resolved by Authority' && (
              <div className="mt-2 rounded-xl bg-emerald-50 px-3 py-2 text-xs font-bold text-emerald-900">
                Action needed: Please confirm if this problem is actually fixed.
              </div>
            )}

            <div className="mt-2 flex items-center justify-end text-xs font-extrabold text-slate-900">
              <span>View Timeline</span>
              <ChevronRight className="h-4 w-4" />
            </div>
          </button>
        ))}
      </div>
    </div>
  );
};
