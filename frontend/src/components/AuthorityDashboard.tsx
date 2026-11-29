import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Clock,
  Filter,
  LogOut,
  RotateCcw,
  Shield,
  SlidersHorizontal,
} from 'lucide-react';
import { api } from '../api';
import type { Authority, Complaint } from '../types';
import { StatusBadge } from './StatusBadge';

const CATEGORIES = [
  '',
  'Water supply',
  'Garbage',
  'Streetlight',
  'Drainage and sewage',
  'Roads and potholes',
  'Other',
];

const STATUSES = [
  '',
  'Registered',
  'Assigned',
  'In Progress',
  'Escalated',
  'Resolved by Authority',
  'Confirmed by Citizen',
  'Reopened',
];

export const AuthorityDashboard: React.FC = () => {
  const [authority, setAuthority] = useState<Authority | null>(null);
  const [username, setUsername] = useState('ward1');
  const [passcode, setPasscode] = useState('1234');
  const [loginError, setLoginError] = useState<string | null>(null);

  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [selected, setSelected] = useState<Complaint | null>(null);
  const [tab, setTab] = useState<'all' | 'escalation'>('all');
  const [catFilter, setCatFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [locFilter, setLocFilter] = useState('');

  const [virtualNow, setVirtualNow] = useState<string>('');
  const [demoNotice, setDemoNotice] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const [actionError, setActionError] = useState<string | null>(null);

  const loadComplaints = async () => {
    const [list, health] = await Promise.all([
      api.listComplaints({
        category: catFilter || undefined,
        status: statusFilter || undefined,
        location: locFilter || undefined,
        escalated_only: tab === 'escalation',
      }),
      api.health(),
    ]);
    setComplaints(list);
    setVirtualNow(health.virtual_now);
    if (selected) {
      const updated = list.find((c) => c.public_id === selected.public_id);
      if (updated) setSelected(updated);
    }
  };

  useEffect(() => {
    if (authority) {
      loadComplaints().catch(() => {});
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [authority, tab, catFilter, statusFilter, locFilter]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);
    try {
      const auth = await api.authorityLogin(username, passcode);
      setAuthority(auth);
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : 'Login failed');
    }
  };

  const handleStatusChange = async (publicId: string, newStatus: string) => {
    if (!authority) return;
    setActionError(null);
    try {
      const updated = await api.updateComplaintStatus(
        publicId,
        newStatus,
        authority.username,
        note.trim() || undefined
      );
      setNote('');
      setSelected(updated);
      await loadComplaints();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Update failed');
    }
  };

  const handleSimulateTime = async (hours: number) => {
    setDemoNotice(null);
    const res = await api.simulateTime(hours);
    setDemoNotice(
      `Advanced virtual clock by +${hours}h. Escalated ${res.escalated_count} complaint(s): ${
        res.escalated_ids.join(', ') || 'none'
      }`
    );
    await loadComplaints();
  };

  const handleResetDemo = async () => {
    setDemoNotice(null);
    await api.resetDemo();
    setSelected(null);
    setDemoNotice('All demo & seeded data reset to initial state.');
    await loadComplaints();
  };

  if (!authority) {
    return (
      <div className="mx-auto max-w-md rounded-2xl border-2 border-slate-300 bg-white p-5 shadow-md">
        <div className="mb-4 flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-900 text-amber-400">
            <Shield className="h-7 w-7" />
          </div>
          <div>
            <h2 className="text-xl font-extrabold text-slate-900">Authority Portal</h2>
            <p className="text-sm text-slate-600">Ward Officer, Municipal Engineer, Commissioner</p>
          </div>
        </div>

        <form onSubmit={handleLogin} className="space-y-3">
          <div>
            <label className="mb-1 block text-sm font-bold text-slate-800">Select Seeded Account</label>
            <select
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-xl border-2 border-slate-300 bg-white px-3 py-3 text-sm font-bold"
            >
              <option value="ward1">ward1 — Ramesh Verma (Level 1: Ward Officer)</option>
              <option value="engineer1">engineer1 — Priya Nair (Level 2: Municipal Engineer)</option>
              <option value="commissioner1">commissioner1 — Dr. Arvind Rao (Level 3: Commissioner)</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-sm font-bold text-slate-800">Passcode (seeded: 1234)</label>
            <input
              type="password"
              value={passcode}
              onChange={(e) => setPasscode(e.target.value)}
              className="w-full rounded-xl border-2 border-slate-300 px-3 py-3 text-sm"
            />
          </div>
          {loginError && <p className="rounded-lg bg-red-100 p-2 text-sm font-bold text-red-900">{loginError}</p>}
          <button
            type="submit"
            className="w-full rounded-xl bg-slate-900 py-3.5 text-base font-extrabold text-white hover:bg-slate-800"
          >
            Sign In as Authority
          </button>
        </form>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      {/* Authority Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-slate-300 bg-white p-4 shadow-sm">
        <div>
          <p className="text-xs font-extrabold uppercase text-amber-700">
            Level {authority.level} • {authority.role_title}
          </p>
          <h2 className="text-xl font-extrabold text-slate-900">{authority.name}</h2>
        </div>
        <button
          onClick={() => setAuthority(null)}
          className="inline-flex items-center gap-1.5 rounded-xl border-2 border-slate-300 px-3 py-2 text-xs font-bold text-slate-800 hover:bg-slate-100"
        >
          <LogOut className="h-4 w-4" />
          <span>Sign Out</span>
        </button>
      </div>

      {/* Demo Panel: Virtual Clock & Reset */}
      <div className="rounded-2xl border-2 border-amber-400 bg-amber-50 p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-extrabold uppercase text-amber-900">Demo Controls (Virtual Clock)</p>
            <p className="text-sm font-bold text-slate-900">
              Current Virtual Time: {virtualNow ? new Date(virtualNow).toLocaleString() : '...'}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => handleSimulateTime(25)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-amber-700 px-3 py-2 text-xs font-extrabold text-white hover:bg-amber-800"
            >
              <Clock className="h-4 w-4" />
              <span>Simulate +25h</span>
            </button>
            <button
              onClick={() => handleSimulateTime(49)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-red-700 px-3 py-2 text-xs font-extrabold text-white hover:bg-red-800"
            >
              <Clock className="h-4 w-4" />
              <span>Simulate +49h</span>
            </button>
            <button
              onClick={handleResetDemo}
              className="inline-flex items-center gap-1.5 rounded-xl border-2 border-slate-400 bg-white px-3 py-2 text-xs font-extrabold text-slate-900 hover:bg-slate-100"
            >
              <RotateCcw className="h-4 w-4" />
              <span>Reset Data</span>
            </button>
          </div>
        </div>
        {demoNotice && <p className="mt-2 rounded-lg bg-white px-3 py-2 text-xs font-bold text-slate-900">{demoNotice}</p>}
      </div>

      {/* Queue Tabs + Filters */}
      <div className="rounded-2xl border-2 border-slate-200 bg-white p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setTab('all')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-extrabold ${
              tab === 'all' ? 'bg-slate-900 text-white' : 'bg-slate-100 text-slate-800'
            }`}
          >
            <SlidersHorizontal className="h-4 w-4" />
            <span>All Complaints ({complaints.length})</span>
          </button>
          <button
            onClick={() => setTab('escalation')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-sm font-extrabold ${
              tab === 'escalation' ? 'bg-red-700 text-white' : 'bg-red-50 text-red-900'
            }`}
          >
            <AlertTriangle className="h-4 w-4" />
            <span>Escalation Queue</span>
          </button>
        </div>

        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          <div className="flex items-center gap-2 rounded-xl border border-slate-300 px-2.5 py-2">
            <Filter className="h-4 w-4 text-slate-500" />
            <select
              aria-label="Filter by category"
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
              className="w-full bg-transparent text-sm font-semibold text-slate-900 focus:outline-none"
            >
              <option value="">All Categories</option>
              {CATEGORIES.filter(Boolean).map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>
          </div>

          <select
            aria-label="Filter by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-semibold text-slate-900"
          >
            <option value="">All Statuses</option>
            {STATUSES.filter(Boolean).map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>

          <input
            type="text"
            value={locFilter}
            onChange={(e) => setLocFilter(e.target.value)}
            placeholder="Filter by area/location..."
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-medium text-slate-900"
          />
        </div>
      </div>

      {/* Main Split: List + Detail */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="space-y-2">
          {complaints.map((c) => (
            <button
              key={c.id}
              onClick={() => setSelected(c)}
              className={`w-full rounded-2xl border-2 p-4 text-left transition ${
                selected?.public_id === c.public_id
                  ? 'border-slate-900 bg-slate-50'
                  : 'border-slate-200 bg-white hover:border-slate-400'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <span className="text-xs font-extrabold text-slate-500">{c.public_id}</span>
                  <h3 className="text-base font-extrabold text-slate-900">{c.category}</h3>
                </div>
                <StatusBadge status={c.status} isCriticalOverdue={c.is_critical_overdue} />
              </div>
              <p className="mt-1 text-sm text-slate-700">
                {c.location_text} • Level {c.escalation_level} ({c.authority_title})
              </p>
            </button>
          ))}
          {complaints.length === 0 && (
            <p className="rounded-2xl border-2 border-dashed border-slate-300 bg-white p-6 text-center text-sm font-semibold text-slate-600">
              No complaints match these filters.
            </p>
          )}
        </div>

        {/* Selected Complaint Detail & Actions */}
        <div>
          {selected ? (
            <div className="rounded-2xl border-2 border-slate-300 bg-white p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="text-xs font-extrabold text-slate-500">{selected.public_id}</p>
                  <h3 className="text-xl font-extrabold text-slate-900">{selected.category}</h3>
                </div>
                <StatusBadge status={selected.status} isCriticalOverdue={selected.is_critical_overdue} />
              </div>

              <div className="space-y-1 text-sm text-slate-800">
                <p><strong>Department:</strong> {selected.department_name}</p>
                <p><strong>Area:</strong> {selected.location_text}</p>
                <p><strong>Authority Level:</strong> Level {selected.escalation_level} ({selected.authority_title})</p>
                <p><strong>Due At:</strong> {new Date(selected.due_at).toLocaleString()}</p>
                <p><strong>Description:</strong> {selected.description}</p>
              </div>

              {/* Status Update Actions */}
              {!['Resolved by Authority', 'Confirmed by Citizen'].includes(selected.status) && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2">
                  <p className="text-xs font-extrabold uppercase text-slate-600">Update Status</p>
                  <input
                    type="text"
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="Optional officer note..."
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                  />
                  {actionError && <p className="text-xs font-bold text-red-700">{actionError}</p>}
                  <div className="flex flex-wrap gap-2">
                    {(selected.status === 'Registered' || selected.status === 'Escalated' || selected.status === 'Reopened') && (
                      <button
                        onClick={() => handleStatusChange(selected.public_id, 'Assigned')}
                        className="rounded-xl bg-indigo-700 px-3 py-2 text-xs font-extrabold text-white hover:bg-indigo-800"
                      >
                        Mark Assigned
                      </button>
                    )}
                    {selected.status !== 'In Progress' && (
                      <button
                        onClick={() => handleStatusChange(selected.public_id, 'In Progress')}
                        className="rounded-xl bg-amber-600 px-3 py-2 text-xs font-extrabold text-white hover:bg-amber-700"
                      >
                        Mark In Progress
                      </button>
                    )}
                    <button
                      onClick={() => handleStatusChange(selected.public_id, 'Resolved by Authority')}
                      className="rounded-xl bg-emerald-700 px-3 py-2 text-xs font-extrabold text-white hover:bg-emerald-800"
                    >
                      Mark Resolved by Authority
                    </button>
                  </div>
                </div>
              )}

              {/* Activity Log */}
              <div>
                <h4 className="mb-2 text-sm font-extrabold text-slate-900">Activity Log</h4>
                <ol className="space-y-2 border-l-2 border-slate-300 pl-3 text-xs">
                  {selected.events.map((ev) => (
                    <li key={ev.id}>
                      <p className="font-bold text-slate-900">{ev.message}</p>
                      <p className="text-slate-500">
                        {ev.actor_name} • {new Date(ev.created_at).toLocaleString()}
                      </p>
                    </li>
                  ))}
                </ol>
              </div>
            </div>
          ) : (
            <div className="rounded-2xl border-2 border-dashed border-slate-300 bg-white p-8 text-center text-sm font-semibold text-slate-500">
              Select a complaint from the list to inspect details, update status, or view its activity log.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
