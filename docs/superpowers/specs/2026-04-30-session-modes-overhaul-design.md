# AI Tutor — Session Modes Overhaul Design
**Date:** 2026-04-30  
**Status:** Approved

---

## Overview

Overhaul the AI Tutor platform to support two new session modes alongside the existing classic mode. Add document (PDF/PPT) ingestion as a knowledge base source. Add an AI avatar (waveform + static image). Add adaptive quiz regeneration.

---

## Two New Modes

### Mode 1: Continuous Tutorial Session
A fixed-structure, lecture-style session where the AI generates and delivers a lecture from course material.

- Admin sets target duration (rough guide, quality over duration), optional topic outline/instructions, and whether Q&A and quiz are enabled at the end.
- AI generates lecture script from ChromaDB (course videos + attached documents) + admin instructions.
- Lecture is delivered paragraph-by-paragraph as TTS audio through the avatar (streamed, not pre-generated).
- Trainee can send text queries during the lecture — answered in chat panel, no audio interruption.
- After lecture: optional Q&A round (voice, via interactive_chain), then optional quiz.
- Quiz can be regenerated: fresh (new questions, same material) or adaptive (focus on wrong answers from previous attempt).

### Mode 2: Interactive Session
An open-ended, back-and-forth tutoring session where the AI proactively guides the trainee.

- No fixed duration.
- Trainee asks questions verbally (or via text fallback).
- AI answers via TTS + avatar, then decides whether to ask a follow-up, suggest a next topic, or check understanding.
- Conversation history maintained throughout session.
- Classic voice-chat mode remains available as a separate option.

---

## Knowledge Base: Document Ingestion

PDFs and PPTs can be uploaded as course material alongside videos.

- Documents can be attached to an existing course OR used standalone.
- Ingestion: text extracted (pymupdf for PDF, python-pptx for PPT) → chunked → embedded → ChromaDB (key: `doc_{id}`).
- Document status: `processing` → `ready` | `error`.
- When a session uses a document as knowledge base, its chroma_key is included in RAG queries alongside any course video transcripts.

---

## Avatar

- Static tutor image + CSS waveform animation (3–5 bars animating height).
- Animation active while TTS audio is playing, idle otherwise.
- Implemented as `AvatarPlayer` component: accepts audio stream chunks, plays sequentially via Web Audio API.
- No third-party avatar API — fully local.

---

## Data Model

### Course (extend existing via Alembic)
```
enabled_modes: ARRAY of Enum('classic', 'continuous', 'interactive')  default=['classic']
```

### Session (extend existing via Alembic)
```
session_type: Enum('classic', 'continuous', 'interactive')  default='classic'
target_duration_mins: Integer nullable
qa_enabled: Boolean default=False
quiz_enabled: Boolean default=True
admin_instructions: Text nullable
```

`session_type` is set at session-creation time when the trainee picks their mode from the course's `enabled_modes`. Admin enables which modes are available per course; trainee chooses one when starting a session.

### Document (new table)
```
id: UUID PK
title: str
file_path: str
file_type: Enum('pdf', 'ppt', 'pptx')
course_id: FK Course nullable  (null = standalone)
chroma_key: str  (e.g. "doc_{id}")
status: Enum('processing', 'ready', 'error')
uploaded_at: datetime
uploaded_by: FK User
```

### QuizAttempt (new table)
```
id: UUID PK
session_id: FK Session
trainee_id: FK User
questions: JSONB
answers: JSONB
score: int
wrong_topics: JSONB  (topic/concept strings extracted from wrong answers, used for adaptive regeneration)
created_at: datetime
```

Existing `TestResult` table remains for classic sessions.

---

## Backend Architecture

### New files

| File | Purpose |
|------|---------|
| `services/document_tasks.py` | Background PDF/PPT ingestion → ChromaDB |
| `ai_engine/chains/lecture_chain.py` | Lecture script generation, streams paragraphs |
| `ai_engine/chains/interactive_chain.py` | Proactive tutor wrapper over rag_chain |
| `api/documents.py` | Upload, list, delete documents; status check |

### Extended files

| File | Change |
|------|--------|
| `api/sessions.py` | Session creation accepts `session_type`; continuous sessions get `/sessions/{id}/lecture` streaming endpoint |
| `api/quiz.py` | Add `POST /quiz/{session_id}/regenerate` with `mode: fresh|adaptive` |
| `db/models.py` | New Session fields, Document model, QuizAttempt model |

### Lecture streaming pipeline
```
lecture_chain → paragraph stream
  → Edge-TTS per paragraph → audio bytes
  → WebSocket → frontend AvatarPlayer plays chunks sequentially
```
Approx 130 words/min TTS rate used to target duration. No full-audio pre-generation.

### Interactive chain behavior
Wraps `rag_chain.py`. After RAG answer, LLM prompted to decide:
- Ask follow-up to check understanding
- Suggest next related topic
- Continue answering if more context needed
System prompt drives proactive behavior.

### Quiz regeneration
`POST /quiz/{session_id}/regenerate { mode: 'fresh'|'adaptive', attempt_id: str }`

- `fresh`: standard ChromaDB query, generate new MCQs, exclude questions already seen in this session.
- `adaptive`: extract topic keywords from `wrong_topics` of referenced `QuizAttempt`, bias ChromaDB query toward those topics, generate MCQs.

---

## Frontend Architecture

### New pages

| Page | Route | Purpose |
|------|-------|---------|
| `ContinuousSessionPage.tsx` | `/session/:id/continuous` | Lecture delivery: avatar (40%) + tabbed content panel (60%) |
| `InteractiveSessionPage.tsx` | `/session/:id/interactive` | Conversation: avatar (top) + chat history (below) |

**ContinuousSessionPage layout:**
- Left panel (40%): AvatarPlayer, lecture progress bar, elapsed/target time indicator
- Right panel (60%): tabs — Lecture (live auto-scrolling transcript) | Chat (text queries) | Quiz (unlocks post-lecture, if enabled)

**InteractiveSessionPage layout:**
- Top: AvatarPlayer (centered)
- Bottom: conversation history (chat bubbles) + voice input (VoiceRecorder) + text input fallback

### New components

| Component | Purpose |
|-----------|---------|
| `AvatarPlayer.tsx` | Static image + CSS waveform, plays streamed audio chunks via Web Audio API |
| `DocumentUpload.tsx` | Admin drag-drop PDF/PPT upload, processing status, optional course attachment |

### Routing additions (`App.tsx`)
```
/session/:id/continuous   → ContinuousSessionPage
/session/:id/interactive  → InteractiveSessionPage
/admin/documents          → document management (admin only)
```

### Mode selector
On `TraineeDashboard`, starting a new session shows a modal with the modes enabled on that course (`Course.enabled_modes`). Trainee picks one; session is created with that `session_type` and routed to the appropriate page.

---

## Key Flows

### Continuous session
1. Admin creates session → `type=continuous`, sets duration target, optional instructions, qa/quiz flags
2. Trainee opens → `ContinuousSessionPage`, WebSocket connects
3. Backend: `lecture_chain` queries ChromaDB → streams paragraphs
4. Per paragraph: Edge-TTS → audio bytes → WebSocket → `AvatarPlayer` plays + transcript updates
5. Trainee text queries → RAG answer in Chat tab (no audio interruption)
6. Lecture ends → if `qa_enabled`: voice Q&A via `interactive_chain`
7. If `quiz_enabled`: QuizPanel unlocks → trainee takes quiz → `QuizAttempt` saved
8. Trainee requests regenerate → fresh or adaptive per config

### Interactive session
1. Admin creates session → `type=interactive`
2. Trainee opens → `InteractiveSessionPage`, WebSocket connects
3. Trainee speaks → `VoiceRecorder` → Whisper STT → `interactive_chain`
4. `interactive_chain`: RAG answer + follow-up/suggestion decision
5. Response → Edge-TTS → `AvatarPlayer` plays
6. Cycle repeats, full conversation history maintained

### Document ingestion
1. Admin uploads PDF/PPT → `POST /documents/upload`
2. Background task extracts text → chunks → embeds → ChromaDB(`doc_{id}`)
3. `Document.status` → `ready`
4. Sessions referencing this doc include `doc_{id}` chroma_key in RAG queries

### Adaptive quiz
1. Trainee completes quiz → `QuizAttempt` saved with `wrong_topics`
2. Trainee clicks "New Quiz" → `POST /quiz/{session_id}/regenerate {mode:'adaptive', attempt_id}`
3. Backend extracts weak topics → biases ChromaDB query → new MCQs generated
4. New `QuizAttempt` created, cycle continues

---

## What Changes vs What Stays

| Existing feature | Status |
|------------------|--------|
| Classic classroom (video + voice chat) | Unchanged |
| YouTube sessions | Unchanged |
| Admin video upload + processing | Unchanged |
| Analytics | Unchanged |
| Auth / JWT | Unchanged |
| ChromaDB / RAG pipeline | Extended (new chroma_keys for docs) |
| QuizPanel | Extended (regenerate button, mode selector) |
| VoiceRecorder | Reused in InteractiveSessionPage |

---

## Out of Scope (this iteration)
- Third-party avatar APIs (D-ID, HeyGen)
- Admin preview/edit of generated lecture script before delivery
- Multi-language TTS
- Trainee analytics per session mode
