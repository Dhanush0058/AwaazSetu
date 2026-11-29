export type SupportedLanguage = 'en-IN' | 'hi-IN' | 'te-IN' | 'ta-IN' | 'kn-IN';

export type VoiceState = 'Idle' | 'Listening' | 'Thinking' | 'Speaking';

export interface Citizen {
  id: number;
  phone_hash: string;
  name?: string | null;
  language: SupportedLanguage;
  consent_given: boolean;
  created_at: string;
}

export interface Authority {
  id: number;
  username: string;
  name: string;
  role_title: string;
  level: number;
  department_id?: number | null;
}

export interface ComplaintEvent {
  id: number;
  event_type: string;
  actor_type: string;
  actor_name: string;
  message: string;
  created_at: string;
}

export interface Complaint {
  id: number;
  public_id: string;
  citizen_id: number;
  category: string;
  description: string;
  original_transcript: string;
  language: string;
  location_text: string;
  landmark?: string | null;
  duration_text?: string | null;
  urgency: string;
  status: string;
  department_id: number;
  department_name?: string | null;
  escalation_level: number;
  authority_title?: string | null;
  is_critical_overdue: boolean;
  created_at: string;
  due_at: string;
  resolved_at?: string | null;
  citizen_confirmed?: boolean | null;
  feedback?: string | null;
  events: ComplaintEvent[];
}

export interface AssistantDraft {
  category?: string | null;
  description?: string | null;
  original_transcript?: string | null;
  location_text?: string | null;
  landmark?: string | null;
  duration_text?: string | null;
  urgency?: string | null;
}

export interface AssistantResponse {
  session_id: string;
  state: string;
  reply_text: string;
  language: string;
  draft?: AssistantDraft | null;
  complaint?: Complaint | null;
  requires_consent: boolean;
  switch_to_text: boolean;
  unclear_count: number;
  action_buttons: string[];
}

export interface ChatMessage {
  id: string;
  sender: 'assistant' | 'citizen';
  text: string;
  timestamp: string;
}
