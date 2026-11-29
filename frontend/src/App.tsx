import { useState } from 'react';
import { FileText, Mic, Shield, UserCheck } from 'lucide-react';
import { api } from './api';
import { AuthorityDashboard } from './components/AuthorityDashboard';
import { ComplaintDetail } from './components/ComplaintDetail';
import { LoginConsentCard, PrivacyDataModal } from './components/ConsentModal';
import { MyComplaints } from './components/MyComplaints';
import { VoiceHome } from './components/VoiceHome';
import { UI_LABELS } from './i18n/templates';
import type { Citizen, SupportedLanguage } from './types';

type Screen = 'voice' | 'list' | 'detail' | 'authority';

export function App() {
  const [citizen, setCitizen] = useState<Citizen | null>(null);
  const [language, setLanguage] = useState<SupportedLanguage>('en-IN');
  const [screen, setScreen] = useState<Screen>('voice');
  const [selectedPublicId, setSelectedPublicId] = useState<string | null>(null);
  const [showPrivacy, setShowPrivacy] = useState(false);

  const labels = UI_LABELS[language] || UI_LABELS['en-IN'];

  const handleCitizenLogin = async (phone: string, name: string, lang: SupportedLanguage) => {
    const loggedIn = await api.citizenLogin(phone, lang, name, true);
    setCitizen(loggedIn);
    setLanguage(lang);
    setScreen('voice');
  };

  const handleDeleteData = async () => {
    if (!citizen) return;
    await api.deleteCitizenData(citizen.id);
    setCitizen(null);
    setShowPrivacy(false);
    setScreen('voice');
  };

  return (
    <div className="min-h-screen bg-slate-50 pb-20 text-slate-900">
      {/* Persistent Prototype Banner & Header */}
      <header className="sticky top-0 z-30 border-b-2 border-slate-200 bg-white shadow-sm">
        <div className="bg-amber-400 px-3 py-1 text-center text-xs font-extrabold tracking-wide text-slate-950">
          {labels.prototypeTag}
        </div>
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-amber-400">
              <Mic className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-extrabold leading-none text-slate-900">AwaazSetu</h1>
              <p className="text-[11px] font-semibold text-slate-500">Voice Civic Assistant</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {citizen && (
              <button
                onClick={() => setShowPrivacy(true)}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-300 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
              >
                <UserCheck className="h-3.5 w-3.5 text-emerald-700" />
                <span>My Data</span>
              </button>
            )}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-5xl px-3 py-5 sm:px-4">
        {screen === 'authority' ? (
          <AuthorityDashboard />
        ) : !citizen ? (
          <LoginConsentCard
            language={language}
            onLanguageChange={setLanguage}
            onLogin={handleCitizenLogin}
          />
        ) : screen === 'voice' ? (
          <VoiceHome
            citizen={citizen}
            language={language}
            onLanguageChange={setLanguage}
            onOpenComplaint={(pid) => {
              setSelectedPublicId(pid);
              setScreen('detail');
            }}
          />
        ) : screen === 'list' ? (
          <MyComplaints
            citizen={citizen}
            onSelectComplaint={(pid) => {
              setSelectedPublicId(pid);
              setScreen('detail');
            }}
          />
        ) : screen === 'detail' && selectedPublicId ? (
          <ComplaintDetail
            publicId={selectedPublicId}
            language={language}
            onBack={() => setScreen('list')}
          />
        ) : null}
      </main>

      {/* Mobile-First Bottom Navigation */}
      <nav
        aria-label="Primary navigation"
        className="fixed bottom-0 left-0 right-0 z-30 border-t-2 border-slate-200 bg-white shadow-lg"
      >
        <div className="mx-auto grid max-w-xl grid-cols-3">
          <button
            onClick={() => setScreen('voice')}
            className={`flex flex-col items-center justify-center py-2.5 text-xs font-extrabold ${
              screen === 'voice' ? 'text-slate-950 bg-amber-100' : 'text-slate-600'
            }`}
          >
            <Mic className="h-5 w-5" />
            <span>{labels.voiceHome}</span>
          </button>
          <button
            onClick={() => setScreen('list')}
            className={`flex flex-col items-center justify-center py-2.5 text-xs font-extrabold ${
              screen === 'list' || screen === 'detail' ? 'text-slate-950 bg-amber-100' : 'text-slate-600'
            }`}
          >
            <FileText className="h-5 w-5" />
            <span>{labels.myComplaints}</span>
          </button>
          <button
            onClick={() => setScreen('authority')}
            className={`flex flex-col items-center justify-center py-2.5 text-xs font-extrabold ${
              screen === 'authority' ? 'text-slate-950 bg-amber-100' : 'text-slate-600'
            }`}
          >
            <Shield className="h-5 w-5" />
            <span>{labels.authorityPortal}</span>
          </button>
        </div>
      </nav>

      {showPrivacy && citizen && (
        <PrivacyDataModal
          citizen={citizen}
          onClose={() => setShowPrivacy(false)}
          onDeleteData={handleDeleteData}
        />
      )}
    </div>
  );
}

export default App;
