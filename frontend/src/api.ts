import type { Authority, Citizen, Complaint, AssistantResponse, SupportedLanguage } from './types';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const errBody = await res.json().catch(() => ({}));
    throw new Error(errBody.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  health: () => request<{ status: string; virtual_now: string; virtual_offset_hours: number }>('/api/health'),

  citizenLogin: (phone: string, language: SupportedLanguage, name?: string, consent_given = true) =>
    request<Citizen>('/api/citizens/login', {
      method: 'POST',
      body: JSON.stringify({ phone, language, name: name || null, consent_given }),
    }),

  deleteCitizenData: (citizenId: number) =>
    request<{ deleted: boolean }>(`/api/citizens/${citizenId}`, { method: 'DELETE' }),

  authorityLogin: (username: string, passcode: string) =>
    request<Authority>('/api/authorities/login', {
      method: 'POST',
      body: JSON.stringify({ username, passcode }),
    }),

  getGreeting: (language: SupportedLanguage) =>
    request<{ language: string; reply_text: string }>(`/api/assistant/greeting?language=${encodeURIComponent(language)}`),

  sendAssistantMessage: (payload: {
    session_id: string;
    citizen_id: number;
    language: SupportedLanguage;
    text: string;
    speech_confidence?: number;
    is_voice?: boolean;
    consent_to_submit?: boolean;
  }) =>
    request<AssistantResponse>('/api/assistant/message', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  resetAssistant: (sessionId: string) =>
    request<{ reset: boolean }>(`/api/assistant/reset?session_id=${encodeURIComponent(sessionId)}`, {
      method: 'POST',
    }),

  listComplaints: (params?: {
    citizen_id?: number;
    category?: string;
    status?: string;
    location?: string;
    escalated_only?: boolean;
  }) => {
    const q = new URLSearchParams();
    if (params?.citizen_id !== undefined) q.set('citizen_id', String(params.citizen_id));
    if (params?.category) q.set('category', params.category);
    if (params?.status) q.set('status', params.status);
    if (params?.location) q.set('location', params.location);
    if (params?.escalated_only) q.set('escalated_only', 'true');
    const qs = q.toString();
    return request<Complaint[]>(`/api/complaints${qs ? `?${qs}` : ''}`);
  },

  getComplaint: (publicId: string) => request<Complaint>(`/api/complaints/${publicId}`),

  updateComplaintStatus: (publicId: string, status: string, authority_username: string, note?: string) =>
    request<Complaint>(`/api/complaints/${publicId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ status, authority_username, note }),
    }),

  submitFeedback: (publicId: string, fixed: boolean, comment?: string) =>
    request<Complaint>(`/api/complaints/${publicId}/feedback`, {
      method: 'POST',
      body: JSON.stringify({ fixed, comment }),
    }),

  simulateTime: (hours: number) =>
    request<{ virtual_now: string; advanced_hours: number; escalated_count: number; escalated_ids: string[] }>(
      '/api/demo/simulate-time',
      { method: 'POST', body: JSON.stringify({ hours }) }
    ),

  resetDemo: () => request<{ reset: boolean; virtual_now: string }>('/api/demo/reset', { method: 'POST' }),
};
