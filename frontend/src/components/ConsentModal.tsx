import React, { useState } from 'react';
import { ShieldCheck, Trash2, X } from 'lucide-react';
import type { Citizen, SupportedLanguage } from '../types';
import { LANGUAGE_OPTIONS } from '../i18n/templates';

interface LoginConsentProps {
  language: SupportedLanguage;
  onLanguageChange: (lang: SupportedLanguage) => void;
  onLogin: (phone: string, name: string, language: SupportedLanguage) => Promise<void>;
}

export const LoginConsentCard: React.FC<LoginConsentProps> = ({
  language,
  onLanguageChange,
  onLogin,
}) => {
  const [phone, setPhone] = useState('9876543210');
  const [name, setName] = useState('Lakshmi Devi');
  const [consent, setConsent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!consent) {
      setError('Please tick the consent box before continuing.');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await onLogin(phone, name, language);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-2xl border-2 border-slate-300 bg-white p-5 shadow-md">
      <div className="mb-4 flex items-center gap-3">
        <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-amber-100 text-amber-800">
          <ShieldCheck className="h-7 w-7" aria-hidden="true" />
        </div>
        <div>
          <h2 className="text-xl font-extrabold text-slate-900">Welcome to AwaazSetu</h2>
          <p className="text-sm text-slate-600">Voice-first civic grievance assistant</p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label className="mb-1 block text-sm font-bold text-slate-800">Preferred Language</label>
          <select
            value={language}
            onChange={(e) => onLanguageChange(e.target.value as SupportedLanguage)}
            className="w-full rounded-xl border-2 border-slate-300 bg-white px-3 py-3 text-base font-semibold text-slate-900"
          >
            {LANGUAGE_OPTIONS.map((l) => (
              <option key={l.code} value={l.code}>
                {l.nativeLabel} ({l.label})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-sm font-bold text-slate-800">
            Mobile Number (Stored as secure hash)
          </label>
          <input
            type="tel"
            required
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="10-digit mobile number"
            className="w-full rounded-xl border-2 border-slate-300 px-3 py-3 text-base font-medium text-slate-900"
          />
          <p className="mt-1 text-xs text-slate-500">Demo citizen code: 9876543210</p>
        </div>

        <div>
          <label className="mb-1 block text-sm font-bold text-slate-800">Your Name (Optional)</label>
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Optional name"
            className="w-full rounded-xl border-2 border-slate-300 px-3 py-3 text-base text-slate-900"
          />
        </div>

        <label className="flex cursor-pointer items-start gap-3 rounded-xl border-2 border-amber-300 bg-amber-50 p-3">
          <input
            type="checkbox"
            checked={consent}
            onChange={(e) => setConsent(e.target.checked)}
            className="mt-1 h-5 w-5 accent-amber-700"
          />
          <span className="text-sm font-medium text-slate-800">
            I consent to AwaazSetu saving my language preference, hashed phone number, and civic complaint
            details. I can view or delete my data anytime.
          </span>
        </label>

        {error && <p className="rounded-lg bg-red-100 p-2.5 text-sm font-bold text-red-900">{error}</p>}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-xl bg-slate-900 py-3.5 text-lg font-extrabold text-white shadow hover:bg-slate-800 disabled:opacity-60"
        >
          {loading ? 'Starting...' : 'Continue to Voice Assistant'}
        </button>
      </form>
    </div>
  );
};

interface PrivacyModalProps {
  citizen: Citizen;
  onClose: () => void;
  onDeleteData: () => Promise<void>;
}

export const PrivacyDataModal: React.FC<PrivacyModalProps> = ({ citizen, onClose, onDeleteData }) => {
  const [deleting, setDeleting] = useState(false);

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await onDeleteData();
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
      <div className="w-full max-w-md rounded-2xl border-2 border-slate-300 bg-white p-5 shadow-xl">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="text-lg font-extrabold text-slate-900">Your Data & Privacy</h3>
          <button
            onClick={onClose}
            aria-label="Close privacy dialog"
            className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-2 rounded-xl bg-slate-100 p-3 text-sm text-slate-800">
          <p><strong>Name:</strong> {citizen.name || 'Not provided'}</p>
          <p><strong>Language:</strong> {citizen.language}</p>
          <p><strong>Consent recorded:</strong> {citizen.consent_given ? 'Yes' : 'No'}</p>
          <p className="break-all text-xs text-slate-600">
            <strong>Phone Hash:</strong> {citizen.phone_hash.slice(0, 24)}...
          </p>
        </div>

        <p className="mt-3 text-xs text-slate-600">
          AwaazSetu only stores minimal data needed to register and track your civic complaints. We do not
          promise outcomes beyond configured SLA deadlines.
        </p>

        <div className="mt-4 flex flex-col gap-2 sm:flex-row">
          <button
            onClick={handleDelete}
            disabled={deleting}
            className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-red-700 px-4 py-3 text-sm font-bold text-white hover:bg-red-800 disabled:opacity-60"
          >
            <Trash2 className="h-4 w-4" />
            <span>{deleting ? 'Deleting...' : 'Delete My Data'}</span>
          </button>
          <button
            onClick={onClose}
            className="flex-1 rounded-xl border-2 border-slate-300 px-4 py-3 text-sm font-bold text-slate-800 hover:bg-slate-100"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
