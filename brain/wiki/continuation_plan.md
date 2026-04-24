# Continuation Plan — AI Tutor (as of 2026-04-24)

## State at Last Session (2026-04-24)

Polish and production-readiness pass complete. All Phase A, B1, B2, C1, C2, D4 tasks done and merged to `frontend`. See `brain/raw/session-2026-04-24.md` for full session log.

---

## Completed ✓

- **A1** — `quizApi.ts` extracted; `QuizPanel.tsx` uses it
- **A2** — `?num_questions` exposed in `GET /quiz/generate/{session_id}` (default 10, range 1–20)
- **B1** — `react-hot-toast` notifications: WS reconnect, upload success/fail, history load fail, quiz answer validation, forgot-password placeholder
- **B2** — `ErrorBoundary` component; wraps `/classroom/:sessionId` and `/admin/courses` routes
- **C1** — CORS origin from `FRONTEND_URL` env var via `Settings(BaseSettings)` in `config.py`
- **C2** — `DELETE /chat/history/{session_id}` backend endpoint; "New Chat" wires to it
- **D1** — Confirmed: `axiosClient.ts` and `chatSocket.ts` already used `VITE_API_URL`/`VITE_WS_URL`
- **D4** — `backend/.env.example` created with all 4 vars documented

---

## Remaining Work (Priority Order)

### Phase B — Polish (continued)

**B3. Mobile Responsive Layout**
- `ClassroomPage` forces 60/40 split — collapses on narrow screens
- On screens < 768px: stack video above, chat/quiz panel below (full width each)
- Chat panel max 50vh when stacked
- Key change: replace `flex` row with `flex-col md:flex-row` + responsive size classes
- File: `frontend/src/pages/ClassroomPage.tsx`

**B4. Session Status Auto-Refresh in AdminDashboard**
- After upload, sessions show "Processing" badge with no update unless user refreshes
- Poll `GET /sessions/{course_id}` every 10 seconds for processing sessions
- Stop polling once all have `transcript_text_id` ("Ready")
- File: `frontend/src/pages/AdminDashboard.tsx`

---

### Phase C — Backend Gaps (continued)

**C3. Session Naming**
- Sessions display as "Session 1", "Session 2" with raw `video_s3_key` visible in admin
- Add optional `title: str` column to `Session` model (nullable, Alembic migration needed)
- Admin sets title during upload; falls back to "Session N" if null
- Files: `backend/app/db/models.py`, `backend/app/schemas/session.py`, `backend/app/api/sessions.py`, `frontend/src/pages/AdminDashboard.tsx`, `frontend/src/pages/TraineeDashboard.tsx`

---

### Phase D — Production Readiness (continued)

**D2. WSS Enforcement**
- Document that `VITE_WS_URL` must use `wss://` in production
- Consider runtime check that warns if WS uses `ws://` when page is HTTPS
- File: `frontend/src/api/chatSocket.ts`

**D3. Alembic Migration Baseline**
- Two DB base dirs exist: `backend/app/database/` and `backend/app/db/` — consolidate to `app/db/`
- Run `alembic revision --autogenerate` to capture current schema as baseline
- Current schema tables: User, Course, Session, ChatHistory, TestResult
- Note: `Session` will need `title` column once C3 is done — do D3 after C3

---

### Phase E — Nice-to-Haves (Low priority)

- **Trainee quiz history** — show past scores on TraineeDashboard (`GET /analytics/user/`)
- **Admin: delete course / session** — confirmation modal before delete
- **Forgot password** — backend SMTP + token-based reset (currently `toast()` placeholder)
- **`?num_questions` UI control** — dropdown/slider in QuizPanel to pick 5/10/15 (backend already supports it, param wired in quizApi.ts)
- **AdminAnalytics ErrorBoundary** — low risk page but consistent with rest of app
- **DELETE /chat/history returns 204** — cosmetic REST convention fix

---

## Recommended Next Session Order

1. B3 (mobile layout — quick Tailwind change)
2. B4 (session status polling — self-contained AdminDashboard change)
3. C3 (session naming — requires Alembic migration)
4. D3 (migration baseline — do after C3)
5. D2 (WSS warning — one-liner)
6. E items as desired

---

## Open Issues Carried Forward

- `GET /sessions/{session_id}` endpoint assumed to return full `Session` object with `transcript_text_id` — confirm before C3
- `generateQuiz` in `quizApi.ts` accepts `numQuestions?` but QuizPanel never passes it — no UI control yet
- `backend/app/database/base.py` exists alongside `backend/app/db/base.py` — orphaned duplicate, remove in D3 pass
- Alembic has no migration versions committed — first autogenerate needed before any schema change (C3)
