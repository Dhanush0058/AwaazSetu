import React, { useEffect, useRef, useState } from 'react';
import {
  Check,
  Edit3,
  Keyboard,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Square,
  Volume2,
  X,
} from 'lucide-react';
import { api } from '../api';
import { useVoice } from '../hooks/useVoice';
import { LANGUAGE_OPTIONS, UI_LABELS } from '../i18n/templates';
import type {
  AssistantDraft,
  ChatMessage,
  Citizen,
  Complaint,
  SupportedLanguage,
} from '../types';
import { StatusBadge } from './StatusBadge';

interface VoiceHomeProps {
  citizen: Citizen;
  language: SupportedLanguage;
  onLanguageChange: (lang: SupportedLanguage) => void;
  onOpenComplaint: (publicId: string) => void;
}

export const VoiceHome: React.FC<VoiceHomeProps> = ({
  citizen,
  language,
  onLanguageChange,
  onOpenComplaint,
}) => {
  const [sessionId, setSessionId] = useState(() => `sess-${Date.now()}`);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [showTextInput, setShowTextInput] = useState(false);
  const [typedText, setTypedText] = useState('');
  const [assistantState, setAssistantState] = useState<string>('greeting');
  const [draft, setDraft] = useState<AssistantDraft | null>(null);
  const [registeredComplaint, setRegisteredComplaint] = useState<Complaint | null>(null);
  const [actionButtons, setActionButtons] = useState<string[]>([]);
  const [submitConsent, setSubmitConsent] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const labels = UI_LABELS[language] || UI_LABELS['en-IN'];
  const voice = useVoice(language);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  // Load greeting when language or session resets
  useEffect(() => {
    let active = true;
    api.getGreeting(language).then((res) => {
      if (!active) return;
      setMessages([
        {
          id: `greet-${Date.now()}`,
          sender: 'assistant',
          text: res.reply_text,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
      voice.speak(res.reply_text, language);
    });
    return () => {
      active = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [language, sessionId]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendToAssistant = async (
    text: string,
    opts?: { isVoice?: boolean; confidence?: number; consentOverride?: boolean }
  ) => {
    const trimmed = text.trim();
    const isVoice = opts?.isVoice ?? false;
    setErrorMsg(null);

    if (trimmed) {
      setMessages((prev) => [
        ...prev,
        {
          id: `user-${Date.now()}`,
          sender: 'citizen',
          text: trimmed,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    }

    voice.setVoiceState('Thinking');
    try {
      const res = await api.sendAssistantMessage({
        session_id: sessionId,
        citizen_id: citizen.id,
        language,
        text: trimmed,
        speech_confidence: opts?.confidence ?? 1.0,
        is_voice: isVoice,
        consent_to_submit: opts?.consentOverride ?? submitConsent,
      });

      setAssistantState(res.state);
      setDraft(res.draft || null);
      setActionButtons(res.action_buttons || []);
      if (res.complaint) {
        setRegisteredComplaint(res.complaint);
      }
      if (res.switch_to_text) {
        setShowTextInput(true);
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `bot-${Date.now()}`,
          sender: 'assistant',
          text: res.reply_text,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
      voice.setVoiceState('Idle');
      voice.speak(res.reply_text, language);
    } catch (err) {
      voice.setVoiceState('Idle');
      setErrorMsg(err instanceof Error ? err.message : 'Assistant error');
    }
  };

  const handleMicToggle = () => {
    if (voice.voiceState === 'Listening') {
      voice.stopListening();
      return;
    }
    voice.startListening((transcript, confidence) => {
      sendToAssistant(transcript, { isVoice: true, confidence });
    });
  };

  const handleTypedSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedText.trim()) return;
    const msg = typedText;
    setTypedText('');
    sendToAssistant(msg, { isVoice: false, confidence: 1.0 });
  };

  const handleEditTranscriptSend = () => {
    if (!voice.liveTranscript.trim()) return;
    const msg = voice.liveTranscript;
    voice.setLiveTranscript('');
    sendToAssistant(msg, { isVoice: false, confidence: 1.0 });
  };

  const handleNewConversation = async () => {
    voice.stopSpeaking();
    voice.stopListening();
    await api.resetAssistant(sessionId).catch(() => {});
    setDraft(null);
    setRegisteredComplaint(null);
    setActionButtons([]);
    setAssistantState('greeting');
    setShowTextInput(false);
    setSessionId(`sess-${Date.now()}`);
  };

  const stateBadgeColor =
    voice.voiceState === 'Listening'
      ? 'bg-red-600 text-white animate-pulse'
      : voice.voiceState === 'Thinking'
      ? 'bg-amber-500 text-slate-950'
      : voice.voiceState === 'Speaking'
      ? 'bg-emerald-600 text-white'
      : 'bg-slate-200 text-slate-800';

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4">
      {/* Top Bar: Language Selector + Visible Voice State */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border-2 border-slate-200 bg-white p-3 shadow-sm">
        <div className="flex items-center gap-2">
          <label htmlFor="lang-select" className="text-xs font-extrabold uppercase text-slate-600">
            Language
          </label>
          <select
            id="lang-select"
            value={language}
            onChange={(e) => onLanguageChange(e.target.value as SupportedLanguage)}
            className="rounded-xl border-2 border-slate-300 bg-slate-50 px-2.5 py-1.5 text-sm font-bold text-slate-900"
          >
            {LANGUAGE_OPTIONS.map((l) => (
              <option key={l.code} value={l.code}>
                {l.nativeLabel}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <span className={`rounded-full px-3 py-1 text-xs font-extrabold ${stateBadgeColor}`}>
            {voice.voiceState}
          </span>
          <button
            onClick={handleNewConversation}
            title="Start New Complaint"
            className="inline-flex items-center gap-1 rounded-xl border-2 border-slate-300 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Conversation Transcript Area */}
      <div className="max-h-72 space-y-3 overflow-y-auto rounded-2xl border-2 border-slate-200 bg-white p-4 shadow-sm">
        {messages.map((m) => (
          <div
            key={m.id}
            className={`flex flex-col ${m.sender === 'citizen' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[88%] rounded-2xl px-4 py-3 text-base font-medium leading-relaxed ${
                m.sender === 'citizen'
                  ? 'bg-slate-900 text-white'
                  : 'border-2 border-amber-200 bg-amber-50 text-slate-900'
              }`}
            >
              {m.text}
            </div>
            <span className="mt-1 text-[11px] font-semibold text-slate-400">
              {m.sender === 'citizen' ? 'You' : 'AwaazSetu'} • {m.timestamp}
            </span>
          </div>
        ))}
        <div ref={chatEndRef} />
      </div>

      {/* Audio Replay / Stop Controls */}
      <div className="flex items-center justify-center gap-3">
        <button
          onClick={voice.replayLast}
          className="inline-flex items-center gap-1.5 rounded-xl border-2 border-slate-300 bg-white px-4 py-2 text-sm font-bold text-slate-800 hover:bg-slate-100"
        >
          <Volume2 className="h-4 w-4 text-emerald-700" />
          <span>{labels.replay}</span>
        </button>
        <button
          onClick={voice.stopSpeaking}
          className="inline-flex items-center gap-1.5 rounded-xl border-2 border-slate-300 bg-white px-4 py-2 text-sm font-bold text-slate-800 hover:bg-slate-100"
        >
          <Square className="h-4 w-4 text-red-700" />
          <span>{labels.stopAudio}</span>
        </button>
      </div>

      {voice.voiceFallbackNotice && (
        <div className="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900">
          {voice.voiceFallbackNotice}
        </div>
      )}

      {/* Confirmation Summary Card */}
      {assistantState === 'confirming' && draft && (
        <div className="rounded-2xl border-2 border-amber-500 bg-amber-50 p-4 shadow-sm">
          <h3 className="mb-2 text-base font-extrabold text-slate-900">Confirm Your Complaint</h3>
          <dl className="space-y-1 text-sm text-slate-800">
            <div><strong>Category:</strong> {draft.category || 'Other'}</div>
            <div><strong>Area / Landmark:</strong> {draft.location_text || 'Not specified'}</div>
            <div><strong>Duration:</strong> {draft.duration_text || 'Not specified'}</div>
          </dl>

          <label className="mt-3 flex cursor-pointer items-center gap-2 text-xs font-bold text-slate-800">
            <input
              type="checkbox"
              checked={submitConsent}
              onChange={(e) => setSubmitConsent(e.target.checked)}
              className="h-4 w-4 accent-amber-700"
            />
            <span>I confirm these details and consent to register this complaint.</span>
          </label>

          <div className="mt-3 grid grid-cols-3 gap-2">
            <button
              onClick={() => sendToAssistant('yes', { isVoice: false, consentOverride: submitConsent })}
              className="flex items-center justify-center gap-1 rounded-xl bg-emerald-700 py-3 text-sm font-extrabold text-white hover:bg-emerald-800"
            >
              <Check className="h-4 w-4" />
              <span>{labels.yes}</span>
            </button>
            <button
              onClick={() => sendToAssistant('no', { isVoice: false })}
              className="flex items-center justify-center gap-1 rounded-xl bg-red-700 py-3 text-sm font-extrabold text-white hover:bg-red-800"
            >
              <X className="h-4 w-4" />
              <span>{labels.no}</span>
            </button>
            <button
              onClick={() => {
                setShowTextInput(true);
                setTypedText(draft.original_transcript || '');
              }}
              className="flex items-center justify-center gap-1 rounded-xl border-2 border-slate-400 bg-white py-3 text-sm font-extrabold text-slate-800"
            >
              <Edit3 className="h-4 w-4" />
              <span>{labels.edit}</span>
            </button>
          </div>
        </div>
      )}

      {/* Feedback Yes/No Buttons when Resolved by Authority */}
      {assistantState === 'awaiting_feedback' && actionButtons.includes('yes') && (
        <div className="rounded-2xl border-2 border-emerald-500 bg-emerald-50 p-4 shadow-sm">
          <p className="mb-3 text-sm font-extrabold text-slate-900">Has the problem actually been fixed?</p>
          <div className="grid grid-cols-2 gap-3">
            <button
              onClick={() => sendToAssistant('yes', { isVoice: false })}
              className="rounded-xl bg-emerald-700 py-3 text-base font-extrabold text-white hover:bg-emerald-800"
            >
              Yes, Fixed
            </button>
            <button
              onClick={() => sendToAssistant('no', { isVoice: false })}
              className="rounded-xl bg-red-700 py-3 text-base font-extrabold text-white hover:bg-red-800"
            >
              No, Still Broken
            </button>
          </div>
        </div>
      )}

      {/* Registered / Tracked Complaint Card */}
      {registeredComplaint && (
        <div className="rounded-2xl border-2 border-emerald-600 bg-white p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-bold uppercase text-slate-500">Complaint ID</p>
              <p className="text-xl font-extrabold text-slate-900">{registeredComplaint.public_id}</p>
            </div>
            <StatusBadge
              status={registeredComplaint.status}
              isCriticalOverdue={registeredComplaint.is_critical_overdue}
            />
          </div>
          <p className="mt-2 text-sm text-slate-700">
            <strong>Department:</strong> {registeredComplaint.department_name} •{' '}
            <strong>Level:</strong> {registeredComplaint.authority_title}
          </p>
          <button
            onClick={() => onOpenComplaint(registeredComplaint.public_id)}
            className="mt-3 w-full rounded-xl bg-slate-900 py-2.5 text-sm font-bold text-white hover:bg-slate-800"
          >
            View Timeline & Details
          </button>
        </div>
      )}

      {/* Live Editable Transcript */}
      {voice.liveTranscript && (
        <div className="rounded-2xl border-2 border-sky-400 bg-sky-50 p-3">
          <p className="mb-1 text-xs font-bold text-sky-900">Live Transcript (editable):</p>
          <div className="flex gap-2">
            <input
              type="text"
              value={voice.liveTranscript}
              onChange={(e) => voice.setLiveTranscript(e.target.value)}
              className="flex-1 rounded-xl border border-sky-300 bg-white px-3 py-2 text-sm font-medium"
            />
            <button
              onClick={handleEditTranscriptSend}
              className="rounded-xl bg-sky-700 px-3 py-2 text-sm font-bold text-white"
            >
              Send
            </button>
          </div>
        </div>
      )}

      {(voice.micError || errorMsg) && (
        <div className="rounded-xl border-2 border-red-400 bg-red-50 p-3 text-sm font-bold text-red-900">
          {voice.micError || errorMsg}
        </div>
      )}

      {/* Huge Primary Microphone Button */}
      <div className="flex flex-col items-center gap-3 py-2">
        <button
          type="button"
          onClick={handleMicToggle}
          className={`flex h-32 w-32 flex-col items-center justify-center rounded-full border-4 shadow-xl transition-transform active:scale-95 ${
            voice.voiceState === 'Listening'
              ? 'border-red-300 bg-red-600 text-white'
              : 'border-amber-300 bg-slate-900 text-white hover:bg-slate-800'
          }`}
          aria-label={voice.voiceState === 'Listening' ? labels.listening : labels.tapToSpeak}
        >
          {voice.voiceState === 'Listening' ? (
            <MicOff className="h-12 w-12" />
          ) : (
            <Mic className="h-12 w-12 text-amber-400" />
          )}
        </button>
        <p className="text-center text-base font-extrabold text-slate-900">
          {voice.voiceState === 'Listening' ? labels.listening : labels.tapToSpeak}
        </p>

        {/* Small "Type instead" Toggle */}
        <button
          type="button"
          onClick={() => setShowTextInput((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-4 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
        >
          <Keyboard className="h-3.5 w-3.5" />
          <span>{showTextInput ? labels.useVoice : labels.typeInstead}</span>
        </button>
      </div>

      {/* Text Fallback Input */}
      {showTextInput && (
        <form onSubmit={handleTypedSubmit} className="flex gap-2 rounded-2xl border-2 border-slate-300 bg-white p-2">
          <input
            type="text"
            value={typedText}
            onChange={(e) => setTypedText(e.target.value)}
            placeholder="Type your message here..."
            className="flex-1 rounded-xl px-3 py-2.5 text-base text-slate-900 focus:outline-none"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-bold text-white hover:bg-slate-800"
          >
            <Send className="h-4 w-4" />
            <span>{labels.send}</span>
          </button>
        </form>
      )}
    </div>
  );
};
