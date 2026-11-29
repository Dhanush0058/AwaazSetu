import { useCallback, useEffect, useRef, useState } from 'react';
import type { SupportedLanguage, VoiceState } from '../types';

interface SpeechRecognitionEventLike {
  results: {
    length: number;
    [idx: number]: {
      isFinal: boolean;
      0: { transcript: string; confidence: number };
    };
  };
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  maxAlternatives: number;
  start: () => void;
  stop: () => void;
  abort: () => void;
  onresult: ((ev: SpeechRecognitionEventLike) => void) | null;
  onerror: ((ev: { error: string }) => void) | null;
  onend: (() => void) | null;
}

export function useVoice(language: SupportedLanguage) {
  const [voiceState, setVoiceState] = useState<VoiceState>('Idle');
  const [liveTranscript, setLiveTranscript] = useState('');
  const [lastConfidence, setLastConfidence] = useState<number>(1.0);
  const [voiceSupported, setVoiceSupported] = useState(true);
  const [micError, setMicError] = useState<string | null>(null);
  const [voiceFallbackNotice, setVoiceFallbackNotice] = useState<string | null>(null);

  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const lastSpokenRef = useRef<string>('');

  useEffect(() => {
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionLike;
      webkitSpeechRecognition?: new () => SpeechRecognitionLike;
    };
    if (!win.SpeechRecognition && !win.webkitSpeechRecognition) {
      setVoiceSupported(false);
    }
  }, []);

  const stopSpeaking = useCallback(() => {
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
    setVoiceState((prev) => (prev === 'Speaking' ? 'Idle' : prev));
  }, []);

  const speak = useCallback(
    (text: string, langOverride?: SupportedLanguage) => {
      if (!text) return;
      lastSpokenRef.current = text;
      if (!('speechSynthesis' in window)) return;

      window.speechSynthesis.cancel();
      const targetLang = langOverride || language;
      const voices = window.speechSynthesis.getVoices();

      // Match exact language, then prefix, then Hindi, then English fallback
      const langPrefix = targetLang.split('-')[0];
      let chosen =
        voices.find((v) => v.lang.toLowerCase() === targetLang.toLowerCase()) ||
        voices.find((v) => v.lang.toLowerCase().startsWith(langPrefix.toLowerCase()));

      if (!chosen && voices.length > 0) {
        chosen =
          voices.find((v) => v.lang.toLowerCase().startsWith('hi')) ||
          voices.find((v) => v.lang.toLowerCase().startsWith('en'));
        if (chosen) {
          setVoiceFallbackNotice(`Device has no ${targetLang} voice; speaking with ${chosen.lang} voice.`);
        }
      } else {
        setVoiceFallbackNotice(null);
      }

      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = chosen ? chosen.lang : targetLang;
      if (chosen) utter.voice = chosen;
      utter.rate = 0.96;

      utter.onstart = () => setVoiceState('Speaking');
      utter.onend = () => setVoiceState('Idle');
      utter.onerror = () => setVoiceState('Idle');

      window.speechSynthesis.speak(utter);
    },
    [language]
  );

  const replayLast = useCallback(() => {
    if (lastSpokenRef.current) {
      speak(lastSpokenRef.current);
    }
  }, [speak]);

  const stopListening = useCallback(() => {
    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop();
      } catch {
        // ignore
      }
    }
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setVoiceState((prev) => (prev === 'Listening' ? 'Idle' : prev));
  }, []);

  const startListening = useCallback(
    async (onFinalResult: (transcript: string, confidence: number) => void) => {
      setMicError(null);
      stopSpeaking();

      const win = window as unknown as {
        SpeechRecognition?: new () => SpeechRecognitionLike;
        webkitSpeechRecognition?: new () => SpeechRecognitionLike;
      };
      const RecognitionCtor = win.SpeechRecognition || win.webkitSpeechRecognition;
      if (!RecognitionCtor) {
        setVoiceSupported(false);
        setMicError('Speech recognition is not supported in this browser. Please use Type instead.');
        return;
      }

      // Request audio with noiseSuppression, echoCancellation, autoGainControl
      try {
        if (navigator.mediaDevices?.getUserMedia) {
          streamRef.current = await navigator.mediaDevices.getUserMedia({
            audio: {
              noiseSuppression: true,
              echoCancellation: true,
              autoGainControl: true,
            },
          });
        }
      } catch {
        setMicError('Microphone permission denied. Please allow mic access or use Type instead.');
        return;
      }

      const rec = new RecognitionCtor();
      rec.lang = language;
      rec.interimResults = true;
      rec.continuous = false;
      rec.maxAlternatives = 1;
      recognitionRef.current = rec;

      let latestFinal = '';
      let latestConf = 1.0;

      rec.onresult = (ev: SpeechRecognitionEventLike) => {
        let combined = '';
        for (let i = 0; i < ev.results.length; i += 1) {
          const item = ev.results[i];
          combined += item[0].transcript;
          if (item.isFinal) {
            latestFinal = combined.trim();
            latestConf = item[0].confidence || 0.85;
            setLastConfidence(latestConf);
          }
        }
        setLiveTranscript(combined.trim());
      };

      rec.onerror = (ev: { error: string }) => {
        if (ev.error === 'no-speech') {
          onFinalResult('', 0);
        } else {
          setMicError(`Voice error: ${ev.error}. You can edit or type below.`);
        }
        stopListening();
      };

      rec.onend = () => {
        if (streamRef.current) {
          streamRef.current.getTracks().forEach((t) => t.stop());
          streamRef.current = null;
        }
        setVoiceState('Idle');
        if (latestFinal) {
          onFinalResult(latestFinal, latestConf);
        }
      };

      setLiveTranscript('');
      setVoiceState('Listening');
      rec.start();
    },
    [language, stopListening, stopSpeaking]
  );

  return {
    voiceState,
    setVoiceState,
    liveTranscript,
    setLiveTranscript,
    lastConfidence,
    voiceSupported,
    micError,
    voiceFallbackNotice,
    startListening,
    stopListening,
    speak,
    stopSpeaking,
    replayLast,
  };
}
