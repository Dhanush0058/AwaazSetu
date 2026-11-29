import React, { useEffect, useState } from 'react';
import { ArrowLeft, CheckCircle2, History, Volume2, XCircle } from 'lucide-react';
import { api } from '../api';
import { useVoice } from '../hooks/useVoice';
import type { Complaint, SupportedLanguage } from '../types';
import { StatusBadge } from './StatusBadge';

interface ComplaintDetailProps {
  publicId: string;
  language: SupportedLanguage;
  onBack: () => void;
}

export const ComplaintDetail: React.FC<ComplaintDetailProps> = ({
  publicId,
  language,
  onBack,
}) => {
  const [complaint, setComplaint] = useState<Complaint | null>(null);
  const [loading, setLoading] = useState(true);
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const voice = useVoice(language);

  const load = async () => {
    setLoading(true);
    try {
      const data = await api.getComplaint(publicId);
      setComplaint(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load complaint');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [publicId]);

  const handleFeedback = async (fixed: boolean) => {
    if (!complaint) return;
    setSubmitting(true);
    setError(null);
    try {
      const updated = await api.submitFeedback(complaint.public_id, fixed, comment.trim() || undefined);
      setComplaint(updated);
      setComment('');
      if (fixed) {
        voice.speak(`Thank you for confirming. Complaint ${updated.public_id} is now closed.`);
      } else {
        voice.speak(
          `Your complaint ${updated.public_id} has been reopened and escalated to ${updated.authority_title}.`
        );
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit feedback');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <p className="p-4 text-sm font-semibold text-slate-600">Loading complaint details...</p>;
  }
  if (!complaint) {
    return (
      <div className="p-4">
        <button onClick={onBack} className="mb-3 inline-flex items-center gap-1 text-sm font-bold text-slate-800">
          <ArrowLeft className="h-4 w-4" /> Back
        </button>
        <p className="text-red-700 font-bold">{error || 'Complaint not found'}</p>
      </div>
    );
  }

  const speakSummary = () => {
    let text = `Complaint ${complaint.public_id}, ${complaint.category}, status is ${complaint.status}, with ${complaint.department_name} at ${complaint.authority_title} level.`;
    if (complaint.status === 'Escalated') {
      text = `Your complaint has exceeded its expected resolution time. It has been escalated for further attention. ${text}`;
    }
    voice.speak(text);
  };

  return (
    <div className="mx-auto max-w-2xl space-y-4">
      <button
        onClick={onBack}
        className="inline-flex items-center gap-1.5 rounded-xl border-2 border-slate-300 bg-white px-3 py-2 text-sm font-bold text-slate-800 hover:bg-slate-100"
      >
        <ArrowLeft className="h-4 w-4" />
        <span>Back</span>
      </button>

      <div className="rounded-2xl border-2 border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs font-extrabold uppercase text-slate-500">{complaint.public_id}</p>
            <h2 className="text-2xl font-extrabold text-slate-900">{complaint.category}</h2>
          </div>
          <StatusBadge status={complaint.status} isCriticalOverdue={complaint.is_critical_overdue} />
        </div>

        <button
          onClick={speakSummary}
          className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-amber-100 px-3 py-2 text-xs font-extrabold text-amber-950 hover:bg-amber-200"
        >
          <Volume2 className="h-4 w-4" />
          <span>Listen to Status</span>
        </button>

        <dl className="mt-4 grid grid-cols-1 gap-2 text-sm text-slate-800 sm:grid-cols-2">
          <div><strong>Department:</strong> {complaint.department_name}</div>
          <div><strong>Authority Level:</strong> Level {complaint.escalation_level} ({complaint.authority_title})</div>
          <div><strong>Area:</strong> {complaint.location_text}</div>
          <div><strong>Duration:</strong> {complaint.duration_text || 'Not specified'}</div>
          <div><strong>Created:</strong> {new Date(complaint.created_at).toLocaleString()}</div>
          <div><strong>Next Deadline:</strong> {new Date(complaint.due_at).toLocaleString()}</div>
        </dl>

        <div className="mt-4 rounded-xl bg-slate-100 p-3 text-sm text-slate-800">
          <p className="font-bold">Description:</p>
          <p>{complaint.description}</p>
          <p className="mt-1 text-xs text-slate-500">Original speech: "{complaint.original_transcript}"</p>
        </div>
      </div>

      {/* Citizen Feedback Flow when Resolved by Authority */}
      {complaint.status === 'Resolved by Authority' && (
        <div className="rounded-2xl border-2 border-emerald-600 bg-emerald-50 p-5 shadow-sm">
          <h3 className="text-lg font-extrabold text-emerald-950">Has the problem actually been fixed?</h3>
          <p className="mt-1 text-sm text-emerald-900">
            The authority marked this resolved. Confirm only if the issue is truly fixed; otherwise it will
            reopen and escalate.
          </p>
          <textarea
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            placeholder="Optional comment (e.g., still leaking, fixed properly)..."
            rows={2}
            className="mt-3 w-full rounded-xl border-2 border-emerald-300 bg-white p-2.5 text-sm"
          />
          {error && <p className="mt-2 text-sm font-bold text-red-800">{error}</p>}
          <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
            <button
              disabled={submitting}
              onClick={() => handleFeedback(true)}
              className="flex items-center justify-center gap-2 rounded-xl bg-emerald-700 py-3 text-base font-extrabold text-white hover:bg-emerald-800 disabled:opacity-60"
            >
              <CheckCircle2 className="h-5 w-5" />
              <span>Yes, It Is Fixed</span>
            </button>
            <button
              disabled={submitting}
              onClick={() => handleFeedback(false)}
              className="flex items-center justify-center gap-2 rounded-xl bg-red-700 py-3 text-base font-extrabold text-white hover:bg-red-800 disabled:opacity-60"
            >
              <XCircle className="h-5 w-5" />
              <span>No, Reopen & Escalate</span>
            </button>
          </div>
        </div>
      )}

      {/* Timeline & Escalation History */}
      <div className="rounded-2xl border-2 border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-3 flex items-center gap-2">
          <History className="h-5 w-5 text-slate-700" />
          <h3 className="text-lg font-extrabold text-slate-900">Activity & Escalation Timeline</h3>
        </div>
        <ol className="space-y-3 border-l-2 border-slate-300 pl-4">
          {complaint.events.map((ev) => (
            <li key={ev.id} className="relative">
              <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-slate-800" />
              <p className="text-sm font-bold text-slate-900">{ev.message}</p>
              <p className="text-xs text-slate-500">
                {ev.actor_name} ({ev.actor_type}) • {new Date(ev.created_at).toLocaleString()}
              </p>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
};
