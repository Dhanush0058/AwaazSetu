import type { SupportedLanguage } from '../types';

export const LANGUAGE_OPTIONS: { code: SupportedLanguage; label: string; nativeLabel: string }[] = [
  { code: 'en-IN', label: 'English', nativeLabel: 'English (India)' },
  { code: 'hi-IN', label: 'Hindi', nativeLabel: 'हिन्दी' },
  { code: 'te-IN', label: 'Telugu', nativeLabel: 'తెలుగు' },
  { code: 'ta-IN', label: 'Tamil', nativeLabel: 'தமிழ்' },
  { code: 'kn-IN', label: 'Kannada', nativeLabel: 'ಕನ್ನಡ' },
];

export const UI_LABELS: Record<SupportedLanguage, {
  tapToSpeak: string;
  listening: string;
  typeInstead: string;
  useVoice: string;
  send: string;
  yes: string;
  no: string;
  edit: string;
  replay: string;
  stopAudio: string;
  myComplaints: string;
  voiceHome: string;
  authorityPortal: string;
  prototypeTag: string;
}> = {
  'en-IN': {
    tapToSpeak: 'Tap to Speak',
    listening: 'Listening... Tap to Stop',
    typeInstead: 'Type instead',
    useVoice: 'Use microphone',
    send: 'Send',
    yes: 'Yes, Confirm',
    no: 'No, Cancel',
    edit: 'Edit',
    replay: 'Replay Voice',
    stopAudio: 'Stop Voice',
    myComplaints: 'My Complaints',
    voiceHome: 'Voice Assistant',
    authorityPortal: 'Authority',
    prototypeTag: 'Prototype — Demo & Seeded Data',
  },
  'hi-IN': {
    tapToSpeak: 'बोलने के लिए दबाएं',
    listening: 'सुन रहा हूँ... रोकने के लिए दबाएं',
    typeInstead: 'टाइप करें',
    useVoice: 'माइक का उपयोग करें',
    send: 'भेजें',
    yes: 'हाँ, दर्ज करें',
    no: 'नहीं, रद्द करें',
    edit: 'बदलें',
    replay: 'फिर से सुनें',
    stopAudio: 'आवाज़ रोकें',
    myComplaints: 'मेरी शिकायतें',
    voiceHome: 'आवाज़ सहायक',
    authorityPortal: 'अधिकारी',
    prototypeTag: 'Prototype — डेमो डेटा',
  },
  'te-IN': {
    tapToSpeak: 'మాట్లాడటానికి నొక్కండి',
    listening: 'వింటున్నాను... ఆపడానికి నొక్కండి',
    typeInstead: 'టైప్ చేయండి',
    useVoice: 'మైక్ వాడండి',
    send: 'పంపండి',
    yes: 'అవును, నమోదు చేయండి',
    no: 'వద్దు, రద్దు చేయండి',
    edit: 'మార్చండి',
    replay: 'మళ్ళీ వినండి',
    stopAudio: 'వాయిస్ ఆపండి',
    myComplaints: 'నా ఫిర్యాదులు',
    voiceHome: 'వాయిస్ అసిస్టెంట్',
    authorityPortal: 'అధికారి',
    prototypeTag: 'Prototype — డెమో డేటా',
  },
  'ta-IN': {
    tapToSpeak: 'பேச அழுத்தவும்',
    listening: 'கேட்கிறேன்... நிறுத்த அழுத்தவும்',
    typeInstead: 'தட்டச்சு செய்யவும்',
    useVoice: 'மைக் பயன்படுத்தவும்',
    send: 'அனுப்பு',
    yes: 'ஆம், பதிவு செய்',
    no: 'இல்லை, ரத்து செய்',
    edit: 'திருத்து',
    replay: 'மீண்டும் கேள்',
    stopAudio: 'குரலை நிறுத்து',
    myComplaints: 'என் புகார்கள்',
    voiceHome: 'குரல் உதவியாளர்',
    authorityPortal: 'அதிகாரி',
    prototypeTag: 'Prototype — டெமோ தரவு',
  },
  'kn-IN': {
    tapToSpeak: 'ಮಾತನಾಡಲು ಒತ್ತಿರಿ',
    listening: 'ಕೇಳುತ್ತಿದ್ದೇನೆ... ನಿಲ್ಲಿಸಲು ಒತ್ತಿರಿ',
    typeInstead: 'ಟೈಪ್ ಮಾಡಿ',
    useVoice: 'ಮೈಕ್ ಬಳಸಿ',
    send: 'ಕಳುಹಿಸಿ',
    yes: 'ಹೌದು, ದಾಖಲಿಸಿ',
    no: 'ಬೇಡ, ರದ್ದುಮಾಡಿ',
    edit: 'ತಿದ್ದುಪಡಿ',
    replay: 'ಮತ್ತೆ ಕೇಳಿ',
    stopAudio: 'ಧ್ವನಿ ನಿಲ್ಲಿಸಿ',
    myComplaints: 'ನನ್ನ ದೂರುಗಳು',
    voiceHome: 'ಧ್ವನಿ ಸಹಾಯಕ',
    authorityPortal: 'ಅಧಿಕಾರಿ',
    prototypeTag: 'Prototype — ಡೆಮೊ ಡೇಟಾ',
  },
};
