# Continuation Plan — AI Tutor (as of 2026-04-25)

## State at Last Session (2026-04-25)

Two major feature passes completed and committed to `frontend`. See `brain/raw/session-2026-04-25.md` for full log.

1. **Chatbot quality overhaul** — markdown rendering, streaming fix, chat history bug, relevance threshold bug, prompt rewrite, TTS improvement
2. **Processing status gating + delete** — admin auto-poll, spinner badge, session delete, classroom not-ready screen, ai_tasks.py DB update, reprocess_videos.py script
3. **B3, D2, C3** — mobile layout, WSS warning, session naming + Alembic migration

---

## Completed ✓

- **A1** — `quizApi.ts` extracted; `QuizPanel.tsx` uses it
- **A2** — `?num_questions` exposed in `GET /quiz/generate/{session_id}` (default 10, range 1–20)
- **B1** — `react-hot-toast` notifications: WS reconnect, upload success/fail, history load fail, quiz answer validation, forgot-password placeholder
- **B2** — `ErrorBoundary` component; wraps `/classroom/:sessionId` and `/admin/courses` routes
- **B3** — ClassroomPage mobile responsive: `flex-col md:flex-row`, `w-full md:w-3/5`, border switches top→left at md
- **B4** — AdminDashboard: auto-poll every 5s for processing sessions; spinner badge; delete button per session
- **C1** — CORS origin from `FRONTEND_URL` env var via `Settings(BaseSettings)` in `config.py`
- **C2** — `DELETE /chat/history/{session_id}` backend endpoint; "New Chat" wires to it
- **C3** — Session naming: nullable `title` column on Session model; Alembic migration `67e09032f4f1`; derived from filename on upload; shown in admin rows and classroom header
- **D1** — Confirmed: `axiosClient.ts` and `chatSocket.ts` already used `VITE_API_URL`/`VITE_WS_URL`
- **D2** — WSS warning: `chatSocket.ts` logs console.warn if page is HTTPS but WS URL uses ws://
- **D4** — `backend/.env.example` created with all 4 vars documented
- **Chatbot quality** — markdown rendering (react-markdown + react-syntax-highlighter), streaming architecture fixed, chat history passed to LLM, relevance threshold removed, system prompt rewritten with CODE GENERATION rules, TTS skips markdown symbols
- **Session delete** — `DELETE /sessions/{session_id}` removes ChromaDB, files, history, test results (admin only)
- **Processing guard** — WS closes 1008 if session not ready; quiz returns 423 if not ready
- **ClassroomPage not-ready screen** — polls every 10s, auto-transitions when pipeline completes
- **ai_tasks.py** — marks `Session.transcript_text_id` after embeddings stored; skips WAV if exists
- **reprocess_videos.py** — management script to re-run pipeline for sessions missing ChromaDB data

---

## Remaining Work (Priority Order)

### Phase D — Production Readiness

**D3. Alembic / DB Directory Cleanup**
- `backend/app/database/base.py` (old) still used by all routes, `app/db/base.py` is empty — not worth migrating now (too risky, no benefit)
- Alembic is now tracking changes properly (stamped + migration applied for C3)
- Future schema changes: just run `alembic revision --autogenerate -m "..."` + `alembic upgrade head` from `backend/`

---

### Phase E — Nice-to-Haves (Low priority)

- **Trainee quiz history** — show past scores on TraineeDashboard (`GET /analytics/user/`)
- **Forgot password** — backend SMTP + token-based reset (currently `toast()` placeholder)
- **`?num_questions` UI control** — dropdown/slider in QuizPanel to pick 5/10/15 (backend already supports it, param wired in quizApi.ts)
- **AdminAnalytics ErrorBoundary** — low risk page but consistent with rest of app
- **DELETE /chat/history returns 204** — cosmetic REST convention fix
- **GROQ_MODEL env var** — model hardcoded as `llama-3.3-70b-versatile` in both chain files; add `GROQ_MODEL` to Settings + `.env.example`

---

## Open Issues Carried Forward

- `backend/app/database/base.py` and `backend/app/db/base.py` coexist — the old one is live, the new one is empty. Leave as-is until a full refactor is warranted.
- `generateQuiz` in `quizApi.ts` accepts `numQuestions?` but QuizPanel never passes it — no UI control yet (Phase E)
- `llama-3.1-8b-instant` blocked at project level in Groq; `llama-3.3-70b-versatile` is the active model
- `react-syntax-highlighter` adds ~600KB to bundle (gzipped ~225KB) — consider lazy-loading if performance matters
