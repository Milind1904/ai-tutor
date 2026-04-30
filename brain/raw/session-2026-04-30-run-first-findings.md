# Session Log — 2026-04-30 — Run-First Findings After Session Modes Overhaul

## Context

After the session modes overhaul, the project was being prepared for a first local run. A codebase comprehension pass reviewed:

- `README.md`
- `CLAUDE.md`
- `docs/superpowers/specs/2026-04-30-session-modes-overhaul-design.md`
- `docs/superpowers/plans/2026-04-30-session-modes-overhaul.md`
- `brain/raw/task-01` through `task-18`
- Main backend/frontend implementation paths for sessions, chat, quizzes, documents, and new mode pages

No application code was changed in this pass.

## Issues Found

### ISSUE-001 — Mode selection is course-level, but backend behavior still depends on `Session.session_type`

**Symptom likely during run:** Continuous and interactive routes may be reachable from the trainee dashboard, but backend behavior can still treat the DB row as a classic session.

**Why:** The trainee UI reads `Course.enabled_modes` and routes the same session to the selected mode:

- `frontend/src/pages/TraineeDashboard.tsx`

But backend mode behavior is keyed off `Session.session_type`:

- `backend/app/api/sessions.py` rejects `/sessions/{id}/lecture` unless `session_type == "continuous"`
- `backend/app/api/chat.py` only routes to `InteractiveChain` when `session_type == "interactive"`
- `backend/app/api/quiz.py` only persists `QuizAttempt` for `continuous` / `interactive`

**Root cause:** `POST /sessions/` accepts the extended session schema but currently only saves:

- `course_id`
- `video_s3_key`
- `title`

It does not persist:

- `session_type`
- `target_duration_mins`
- `qa_enabled`
- `quiz_enabled`
- `admin_instructions`

So newly uploaded sessions default to `classic`.

**Files:**

- `backend/app/api/sessions.py`
- `backend/app/schemas/session.py`
- `frontend/src/pages/TraineeDashboard.tsx`
- `frontend/src/api/courseApi.ts`

**Likely fix direction:** Decide whether modes are per-course runtime choices or persisted per-session variants. Then either:

- Remove strict `Session.session_type` gating and route by requested mode, or
- Create/update distinct session rows with the chosen `session_type`.

---

### ISSUE-002 — Continuous lecture WebSocket likely closes for newly uploaded sessions

**Symptom likely during run:** Trainee chooses Continuous Tutorial, page opens, then lecture stream fails or never starts.

**Observed during test run:** After uploading a 3 hour ML video, classic mode worked: `/chat/{session_id}` connected, ChromaDB retrieved chunks, Groq returned 200, and TTS generated audio. Continuous mode failed immediately:

```text
WebSocket /sessions/096c74c6-cef8-4fe0-a5da-25357030ea4e/lecture?... 403
connection rejected (403 Forbidden)
```

**Why:** `/sessions/{session_id}/lecture` checks:

```python
if not session_record or session_record.session_type != "continuous":
    await websocket.close(code=1008, reason="Not a continuous session")
```

Because newly created sessions default to `classic`, this rejects the WebSocket even when the course has continuous mode enabled.

**Files:**

- `backend/app/api/sessions.py`
- `frontend/src/pages/ContinuousSessionPage.tsx`

---

### ISSUE-003 — Interactive page likely uses classic RAG behavior for newly uploaded sessions

**Symptom likely during run:** Trainee chooses Interactive Session, but responses behave like classic chat and may not use proactive follow-up behavior.

**Why:** `chat.py` computes:

```python
is_interactive = session_record.session_type == "interactive"
```

and only then routes to `InteractiveChain`. Since newly created sessions default to `classic`, the route falls back to `RAGChain`.

**Files:**

- `backend/app/api/chat.py`
- `backend/app/ai_engine/chains/interactive_chain.py`
- `frontend/src/pages/InteractiveSessionPage.tsx`

---

### ISSUE-004 — Extended session fields are not exposed in admin upload UI

**Symptom likely during run:** Admin can toggle course modes, but cannot configure target duration, Q&A enabled, quiz enabled, or admin instructions for continuous sessions.

**Why:** The data model and schemas support these fields, but `AdminDashboard.tsx` only has course mode toggles and video/document upload. `createSession()` only sends `course_id`, `video_url`, and optional `title`.

**Files:**

- `frontend/src/pages/AdminDashboard.tsx`
- `frontend/src/api/courseApi.ts`
- `backend/app/api/sessions.py`

---

### ISSUE-005 — Quiz generation/regeneration does not really use all document Chroma keys

**Symptom likely during run:** Quizzes may ignore uploaded course PDFs/PPTs and mostly quiz from the video transcript.

**Why:** `regenerate_quiz()` builds `chroma_keys` from video + ready documents, but then picks only:

```python
primary_key = chroma_keys[0]
```

and passes that single key into `QuizChain.generate_quiz()`. `QuizChain` itself accepts only one `session_id` key.

**Files:**

- `backend/app/api/quiz.py`
- `backend/app/ai_engine/chains/quiz_chain.py`

**Likely fix direction:** Extend `QuizChain` to accept multiple Chroma keys, or add a multi-key retrieval helper matching `LectureChain` / `InteractiveChain`.

---

### ISSUE-006 — `QuizAttempt.questions` does not receive full MCQ objects from the frontend

**Symptom likely during run:** Saved `QuizAttempt.questions` may contain answer-shaped objects rather than the original full question/options/explanation payload.

**Why:** Backend `QuizSubmitSchema` supports optional `questions`, but `QuizPanel.handleSubmitQuiz()` sends only:

```ts
{
  session_id,
  answers: [...]
}
```

Backend falls back to:

```python
questions=payload.questions or [a.dict() for a in payload.answers]
```

**Files:**

- `frontend/src/components/QuizPanel.tsx`
- `backend/app/api/quiz.py`

---

### ISSUE-007 — Frontend quiz response type is missing `attempt_id`

**Symptom likely during run:** TypeScript needed a cast to read `attempt_id`; future changes may miss this field.

**Why:** Backend returns `attempt_id`, but `QuizSubmitResponse` does not include it. `QuizPanel` uses:

```ts
const dataAny = data as any;
```

**Files:**

- `frontend/src/types/index.ts`
- `frontend/src/components/QuizPanel.tsx`
- `backend/app/api/quiz.py`

---

### ISSUE-008 — Session delete does not remove `QuizAttempt` rows

**Symptom likely during run:** Deleting a session that has continuous/interactive quiz attempts may fail due to FK constraints, or leave dependent rows if constraints allow it.

**Why:** `delete_session()` deletes `ChatHistory` and `TestResult`, then deletes the `Session`, but does not delete `QuizAttempt`.

**Files:**

- `backend/app/api/sessions.py`
- `backend/app/db/models.py`

---

### ISSUE-009 — Continuous lecture generation blocks inside async WebSocket handler

**Symptom possible under load:** While a lecture is being generated/streamed, other requests or WebSockets may stall.

**Why:** `stream_lecture_paragraphs()` is a synchronous generator over a Groq streaming call, used directly inside an async WebSocket endpoint.

**Files:**

- `backend/app/api/sessions.py`
- `backend/app/ai_engine/chains/lecture_chain.py`

**Likely fix direction:** Move generation into `asyncio.to_thread()` or refactor the chain to async streaming.

---

### ISSUE-010 — Session modes migration is not idempotent

**Symptom possible during setup:** If `Base.metadata.create_all()` has already created new tables/columns before Alembic runs, the migration may fail with duplicate table/column errors.

**Why:** Earlier YouTube migration was made idempotent because startup `create_all()` caused `DuplicateTable`. The new migration uses plain `op.create_table()` / `op.add_column()` without existence guards.

**Files:**

- `backend/alembic/versions/7cb861da5064_session_modes_overhaul.py`
- `backend/app/main.py`

**Note:** The task log explicitly notes this was not fixed because the migration had already applied successfully in dev.

---

### ISSUE-011 — Groq model blocked again after overhaul run

**Observed during run:** Chat WebSocket connected successfully and RAG retrieved chunks from ChromaDB, but the Groq chat completion failed:

```text
HTTP Request: POST https://api.groq.com/openai/v1/chat/completions "HTTP/1.1 403 Forbidden"
The model `llama-3.3-70b-versatile` is blocked at the project level.
```

**Why this is happening:** This is not caused by ChromaDB retrieval or the session modes pipeline. The request reaches Groq and is rejected by Groq project permissions for the configured model.

This repeats the model-access class of issue from `brain/raw/session-2026-04-25.md`, where `llama-3.1-8b-instant` was project-blocked and `llama3-8b-8192` was decommissioned. At that time, `llama-3.3-70b-versatile` worked, but it is now blocked for the current Groq project/API key.

**Current code path:**

- `backend/app/core/config.py` defaults `GROQ_MODEL` to `llama-3.3-70b-versatile`
- `backend/app/ai_engine/chains/rag_chain.py`, `quiz_chain.py`, `interactive_chain.py`, and `lecture_chain.py` use `settings.GROQ_MODEL`
- `docker-compose.yml` only injects `DATABASE_URL`; the model must come from `backend/.env` or the default is used

**Immediate fix direction:** Either enable `llama-3.3-70b-versatile` in Groq project settings, or set `GROQ_MODEL` in `backend/.env` to a model allowed by the current Groq project, then restart the backend container.

**Related note:** ChromaDB telemetry warning is noisy but not the blocker:

```text
Failed to send telemetry event ClientStartEvent: capture() takes 1 positional argument but 3 were given
```

The actual blocker is the Groq 403 model permission error.

## Suggested Fix Order Later

1. Resolve the mode model mismatch: course-level runtime mode vs persisted session type.
2. Fix `create_session()` to persist the extended fields or introduce a selected-mode session creation/update flow.
3. Fix continuous WebSocket and interactive chat routing according to the chosen model.
4. Add `QuizAttempt` cleanup on session delete.
5. Include documents in quiz retrieval.
6. Align frontend quiz payload/response types.
7. Decide whether to make the new Alembic migration idempotent for first-run reliability.
