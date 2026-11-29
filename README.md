# AwaazSetu

**AwaazSetu** ("Voice Bridge") is a voice-first, multilingual AI civic grievance platform that enables Indian citizens to report civic problems, track their status, and automatically escalate unresolved issues simply by speaking in English, Hindi, Telugu, Tamil, Kannada, or code-mixed blends.

> **Prototype Notice:** All seeded complaints, citizen accounts, authority accounts, and time-simulation controls are for demonstration only.

---

## Key Features

- **Voice-First Multilingual Interface**:
  - Supports `en-IN`, `hi-IN`, `te-IN`, `ta-IN`, and `kn-IN` via browser Web Speech API (`SpeechRecognition` + `speechSynthesis`) with `noiseSuppression`, `echoCancellation`, and `autoGainControl`.
  - Live editable transcript, visible voice state (`Idle`, `Listening`, `Thinking`, `Speaking`), Replay & Stop audio controls, and a "Type instead" fallback.
  - Unclear speech detection: asks the citizen to repeat only the unclear part; switches to text input after two consecutive failures.
  - Optional `/api/stt` endpoint for server-side Whisper transcription.
- **Backend-Only AI Extraction + Offline Fallback**:
  - Calls an OpenAI-compatible LLM (`temperature=0`) returning strict JSON (`intent`, `language_detected`, `category`, `description`, `location_text`, `landmark`, `duration_text`, `urgency`, `missing_fields`, `confidence`, `unclear_parts`, `next_question`).
  - Retries once on invalid JSON and falls back to a deterministic multilingual + code-mixed keyword/rule engine when no `LLM_API_KEY` is configured.
- **Civic Business Rules & Escalation Engine**:
  - **Categories & SLAs**:
    - Water supply -> Water Board (`48h`)
    - Garbage -> Sanitation (`24h`)
    - Streetlight -> Electrical (`48h`)
    - Drainage and sewage -> Drainage (`72h`)
    - Roads and potholes -> Roads and Buildings (`7 days`)
    - Other -> General Grievance Cell (`5 days`)
  - **Escalation Chain**: Level 1 (`Ward Officer`) -> Level 2 (`Municipal Engineer`) -> Level 3 (`Commissioner`). Overdue complaints escalate automatically via APScheduler + Virtual Clock, setting a new deadline of 50% of the original SLA and flagging Level 3 overdue items as `Critical Overdue`.
  - **Honesty Rule**: Only an authenticated authority can mark a complaint `Resolved by Authority`. The assistant asks the citizen *"Has the problem actually been fixed?"* — if "no", the complaint is reopened and escalated.
- **Trust & Privacy**:
  - Explicit consent before saving personal data and before submitting a complaint.
  - Minimal data collected: language preference, hashed phone number (`SHA-256` with salt), and optional name.
  - Citizens can view and delete their data at any time (`My Data` -> `Delete My Data`).

---

## Tech Stack

- **Frontend**: React + TypeScript (Vite), Tailwind CSS, Lucide Icons (mobile-first, tested for 360px viewports)
- **Backend**: Python FastAPI, SQLAlchemy + SQLite, Pydantic, APScheduler

---

## Setup & Running Locally

### 1. Environment Variables

Copy `.env.example` to `.env` (in `backend/.env` or project root) if you want to configure an LLM or Whisper:

```bash
cp .env.example backend/.env
```

- `LLM_API_KEY`: Optional. Leave empty to use the built-in offline multilingual rule engine.
- `ENABLE_WHISPER`: Optional (`false` by default). Set `true` if `openai-whisper` is installed.

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Run backend unit & end-to-end tests:

```bash
cd backend
.\.venv\Scripts\python -m pytest -v
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in Chrome/Edge (recommended for Web Speech API).

---

## Seeded Demo Accounts

- **Demo Citizen**: Phone `9876543210` (Name: `Lakshmi Devi`, Language: `te-IN`)
- **Authority Accounts** (Passcode for all: `1234`):
  - `ward1` — Ramesh Verma (Level 1: Ward Officer)
  - `engineer1` — Priya Nair (Level 2: Municipal Engineer)
  - `commissioner1` — Dr. Arvind Rao (Level 3: Commissioner)

---

## Reasonable Assumptions Made

1. **Authentication**: For a frictionless prototype, citizens sign in using a phone number (stored only as a salted SHA-256 hash) and consent checkbox without OTP SMS delivery. Authorities use seeded username + passcode (`1234`).
2. **Virtual Clock Persistence**: The virtual clock offset (`virtual_offset_hours`) is stored in SQLite (`system_state`) so "Simulate time passing" works consistently across API requests, APScheduler ticks, and page reloads.
3. **Device TTS Fallback**: Because some browsers/OSes lack native `te-IN`, `ta-IN`, or `kn-IN` `speechSynthesis` voices, the frontend automatically falls back to `hi-IN` or `en-IN` voices while always displaying the full text in the selected language.
4. **In-Memory Conversation Sessions**: Active multi-turn voice/text assistant sessions are held in memory keyed by `session_id`, while all registered complaints, citizens, and activity logs are persisted in SQLite.
