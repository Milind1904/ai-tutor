# Plan — Fix Issues After Session-Modes Overhaul

> Source plan, dated 2026-04-30. Drafted in plan mode after reviewing
> `brain/raw/session-2026-04-30-run-first-findings.md`,
> `brain/raw/session-2026-04-30-mode-mismatch-test.md`,
> `brain/raw/session-2026-04-30-document-upload-422.md`,
> `brain/raw/session-2026-04-30-lecture-access-gap.md`.
> Stored here for later execution.

## Context

The session-modes overhaul shipped, but a first run + manual test surfaced 12 issues across three files in `brain/raw/`:
- `session-2026-04-30-run-first-findings.md` (ISSUE-001 → ISSUE-011)
- `session-2026-04-30-mode-mismatch-test.md` (continuous WS 403, interactive falls back to RAG)
- `session-2026-04-30-document-upload-422.md` (multipart upload broken by global JSON header)
- `session-2026-04-30-lecture-access-gap.md` (document-backed courses are not launchable because they do not create sessions)

Root cause for the biggest cluster (ISSUE-001/002/003/004): the frontend selects mode at the **course** level (`Course.enabled_modes`) but the backend gates behavior on `Session.session_type`. `create_session()` drops the new mode fields, so every uploaded session is `session_type='classic'`. Continuous WS returns 403, Interactive falls back to RAG, admin has no UI for the per-mode config fields.

User decision (this session): **course-level runtime mode**. Admin enables modes per course; trainee picks at runtime. Mode-config fields (`target_duration_mins`, `qa_enabled`, `quiz_enabled`, `admin_instructions`) move to `Course`. Trainee's runtime mode choice travels as a query param/payload field on chat + lecture WS calls. ISSUE-011 (Groq 403) is config, not code — handle in `.env`, no plan work.

Intended outcome: a fresh upload works in all enabled modes without DB surgery; admin sets mode + per-mode config once per course; quiz uses all attached docs; document upload no longer 422s; cascade deletes are clean.

## Scope summary

| ID | Issue | Status in plan |
|----|-------|----------------|
| 001 | Mode model mismatch | Fix — refactor to course-level |
| 002 | Continuous WS 403 | Fix (cascades from 001) |
| 003 | Interactive falls back to RAG | Fix (cascades from 001) |
| 004 | Admin UI missing extended fields | Fix — add to course edit panel |
| 005 | Quiz only uses 1 chroma key | Fix — multi-key in `QuizChain` |
| 006 | `QuizAttempt.questions` missing payload | Fix — frontend sends full MCQs |
| 007 | `attempt_id` missing from frontend type | Fix — extend type |
| 008 | Session delete doesn't clear `QuizAttempt` | Fix — explicit delete in handler |
| 009 | Lecture sync generator inside async WS | Fix — wrap in `asyncio.to_thread` |
| 010 | Migration not idempotent | Fix — guard with inspector |
| 011 | Groq model 403 | **Deferred** — `.env` config |
| 012 (doc-upload-422) | Axios global JSON header breaks multipart | Fix — remove global default |
| 013 | Admin cannot safely delete courses | Fix — explicit destructive flow with typed confirmation |

## Revised design notes

This plan is implementable, but it needs a few corrections before execution:

- The course-level mode model remains the right direction, but session pages currently fetch only `SessionResponse`. To avoid extra frontend fetch churn, `SessionResponse` should continue to expose the effective mode config fields, populated from the parent `Course` by API handlers.
- ISSUE-010 cannot be fixed only in a later migration if the broken migration fails before Alembic reaches the new revision. The existing overhaul migration must be made idempotent first, then a new migration can add course-level config and FK cascade changes.
- Runtime mode validation needs to work for both HTTP routes and WebSockets. The shared helper should not only raise `HTTPException`; WebSocket handlers need explicit close behavior.
- Quiz generation, submit, and regenerate must all use the runtime mode and course config. First-generation quiz should use all available chroma keys, not only regenerate.
- `qa_enabled` and `quiz_enabled` must be enforced server-side, not only hidden in the UI.

## Design

### Mode model (fixes 001, 002, 003)

**Mode becomes a runtime parameter, not stored on the Session.**

- `Course` owns: `enabled_modes`, `target_duration_mins`, `qa_enabled`, `quiz_enabled`, `admin_instructions`.
- `Session` keeps `session_type` column nullable for backward compat — we stop reading it, but don't drop yet (defer column drop to a later cleanup).
- WS endpoints accept a `mode` query param: `?mode=classic|continuous|interactive`, validated against the parent course's `enabled_modes`. Default `classic` if absent.
- HTTP quiz endpoints accept the same runtime mode, either as a query param or payload field depending on endpoint shape.
- Session API responses expose effective course config for frontend compatibility:
  - `target_duration_mins`
  - `qa_enabled`
  - `quiz_enabled`
  - `admin_instructions`
  These values are derived from `Course`, not `Session`.

**Validation helper** (new) — `backend/app/api/_mode.py`:
```python
VALID_MODES = {"classic", "continuous", "interactive"}

class ModeValidationError(ValueError):
    pass

def resolve_mode(course: Course, requested: str | None) -> str:
    if requested is None:
        requested = "classic"
    if requested not in VALID_MODES:
        raise ModeValidationError(f"Unknown mode: {requested}")
    if requested not in (course.enabled_modes or ["classic"]):
        raise ModeValidationError(f"Mode {requested} not enabled for course")
    return requested
```

HTTP routes catch `ModeValidationError` and raise `HTTPException(400, ...)`.
WebSocket routes catch it and close with code `1008`.

Add a small helper for repeated session/course loading:
```python
def get_session_course_or_404(db: Session, session_id: str) -> tuple[SessionModel, Course]:
    ...
```

Keep this helper local to `backend/app/api/_mode.py` or split into `_session_context.py` if imports get noisy.

### Backend changes

**`backend/app/db/models.py`**
- Add to `Course`: `target_duration_mins INT NULL`, `qa_enabled BOOLEAN DEFAULT TRUE`, `quiz_enabled BOOLEAN DEFAULT TRUE`, `admin_instructions TEXT NULL`.
- `Session.session_type` — leave column for backward compatibility, but stop reading it for runtime behavior.
- Leave deprecated `Session.target_duration_mins`, `Session.qa_enabled`, `Session.quiz_enabled`, `Session.admin_instructions` columns in place for now. Do not write new values to them.
- `QuizAttempt.session_id` FK → add `ondelete="CASCADE"`.
- `QuizAttempt.trainee_id` FK → add `ondelete="CASCADE"` only if deleting users is expected to remove their attempts. Otherwise leave it non-cascade and keep explicit cleanup. Prefer matching the rest of the app's user-delete behavior.

**Alembic migrations**

1. **Patch existing migration first** — `backend/alembic/versions/7cb861da5064_session_modes_overhaul.py`
   - Make the current migration idempotent using `sa.inspect(bind)`.
   - Guard `create_table`, `create_index`, and `add_column` operations.
   - This directly fixes ISSUE-010. A later migration cannot rescue a database if this migration fails before Alembic marks it complete.

2. **New migration** — `backend/alembic/versions/<new>_course_mode_config.py`
   - Use the same idempotent style.
   - Add the four `Course` columns:
     - `target_duration_mins`
     - `qa_enabled`
     - `quiz_enabled`
     - `admin_instructions`
   - Backfill course config from existing session config where possible:
     - For each course, use the first non-null session value for `target_duration_mins` and `admin_instructions`.
     - For booleans, preserve existing defaults if no session value exists.
   - Alter `quiz_attempts.session_id` FK to add `ON DELETE CASCADE`.
   - Do not drop deprecated session config columns yet.

**`backend/app/schemas/course.py`**
- Extend `CourseResponse` + add `CourseUpdate` to include the four new fields.

**`backend/app/schemas/session.py`**
- `SessionCreate` keeps `session_type` (for now) but it is ignored by the create route. Mark deprecated with a comment.
- `SessionResponse` keeps the mode-config fields for frontend compatibility, but API handlers fill them from the parent `Course`. They should be documented as effective course-level values.

**`backend/app/api/courses.py`**
- `PUT /courses/{id}` already exists; extend to accept the four new fields. Admin-only.
- Validate `enabled_modes`:
  - every value must be one of `classic`, `continuous`, `interactive`
  - at least one mode must remain enabled
- Return full `CourseResponse` fields from create/update/list.

**`backend/app/api/sessions.py`**
- `create_session()` — store only `course_id`, `video_s3_key`, `title`. Stop persisting `session_type` (already does).
- `delete_session()` — add explicit `db.query(QuizAttempt).filter_by(session_id=...).delete()` before deleting `ChatHistory`/`TestResult`/`Session` (FK cascade is the safety net; explicit delete is for clarity).
- `get_session_by_id()` and `get_sessions_for_course()` — return effective course config fields on each session response by loading the parent `Course`.
- Lecture WS `/sessions/{id}/lecture`:
  - Accept `mode: str | None = Query(None)`.
  - Load `Session` + parent `Course`.
  - Validate `resolve_mode(course, mode)`.
  - Require resolved mode to equal `"continuous"`; close with `1008` otherwise.
  - Pull `target_duration_mins` and `admin_instructions` from `course`, not `session`.
  - If `course.quiz_enabled` is false, omit/disable only quiz behavior; lecture still works.
  - If there are no ready chroma keys, send a clean error message instead of starting an empty lecture.
  - Fix ISSUE-009: wrap `for paragraph in stream_lecture_paragraphs(...)` in `asyncio.to_thread` — use a queue pattern: producer thread pushes paragraphs to an `asyncio.Queue`, async loop sends them. Or simpler: convert the generator call to `await asyncio.to_thread(list, generator)` per chunk-batch, but that loses streaming. Preferred: `run_in_executor` + queue. Implementation note for plan exec: see `asyncio.run_in_executor` + `queue.SimpleQueue` bridge or `aiostream`.

**`backend/app/api/chat.py`**
- Accept `?mode=` query param on the chat WS. Pass through `resolve_mode(course, mode)`.
- Replace `is_interactive = session.session_type == "interactive"` with `mode == "interactive"`.
- For `mode == "continuous"` and `course.qa_enabled is False`, close with `1008` and reason `"Q&A disabled for this course"`.
- Quiz/RAG paths stay as-is in the chat handler (mode just selects engine).

**`backend/app/api/quiz.py`**
- `generate_quiz`, `submit_quiz`, `regenerate_quiz` accept optional `mode` (query/body). Use it instead of `session.session_type`.
- Load parent `Course`, validate mode, and enforce `course.quiz_enabled`.
- First quiz generation and regeneration both build the full chroma key list:
  - video transcript key if ready
  - all ready course document keys
- If no chroma keys are available, return a clear `400` or `423` depending on whether the video is still processing.
- Persistence behavior:
  - `submit_quiz`: write `QuizAttempt` when `mode in ("continuous","interactive")`, else `TestResult`.
- ISSUE-005: extend `QuizChain.generate_quiz` to accept `chroma_keys: list[str]` (plus a back-compat single-string path). Update `_retrieve_content_for_quiz` to fan out across keys (mirror `LectureChain._retrieve_lecture_context`).

**`backend/app/ai_engine/chains/quiz_chain.py`**
- Preserve backward compatibility with existing callers, including YouTube:
  - Either keep the parameter name `session_id` and accept `str | list[str]`
  - Or add `chroma_keys: list[str] | str | None = None` while keeping `session_id` usable.
- Normalize to a list internally.
- `_retrieve_content_for_quiz` queries each key with `BROAD_QUERIES`, dedupes, caps at `num_chunks`.
- `topic_focus` retrieval also fans out across the same key list.

### Frontend changes

**`frontend/src/api/axiosClient.ts`** (fix 012)
- Remove the global `headers: { "Content-Type": "application/json" }`. Axios sets JSON automatically when posting JS objects, and lets the browser set `multipart/form-data; boundary=...` when posting `FormData`.

**`frontend/src/api/documentsApi.ts`**
- After axiosClient fix above, no override needed. Remove any explicit `Content-Type` if present (also clean up `uploadVideo` in `courseApi.ts` for the same reason).

**`frontend/src/api/courseApi.ts`**
- Extend `UpdateCoursePayload` to `{ title, description, enabled_modes?, target_duration_mins?, qa_enabled?, quiz_enabled?, admin_instructions? }`.
- Add typed `updateCourse()` that PUTs all fields. Replace the raw `axiosClient.put` call in `AdminDashboard.tsx` with this.
- `Course` type and create/update responses should include all course config fields.

**`frontend/src/pages/AdminDashboard.tsx`**
- In the per-course edit area where mode toggles already live: add inputs for `target_duration_mins` (number), `qa_enabled` + `quiz_enabled` (checkboxes), `admin_instructions` (textarea).
- These are only meaningful when continuous/interactive are enabled — render conditionally to keep UI clean.
- Use `updateCourse()` instead of raw `axiosClient.put`.
- Preserve all existing course fields when saving one field so updates do not accidentally reset config.
- Keep the existing video upload + DocumentUpload sections.
- Add admin course deletion UI:
  - first click opens a destructive confirmation modal
  - second confirmation requires typing the exact course title
  - the delete action remains disabled until the typed value matches the course title exactly
  - modal copy must clearly state that sessions, documents, quizzes, chat history, and related derived data will be deleted
  - after successful deletion, remove the course from local state and return the admin to a stable dashboard view

**`frontend/src/api/chatSocket.ts`**
- Constructor accepts optional `mode`. Append `&mode=...` to the URL.
- Build WebSocket URLs with `URLSearchParams` so token/mode escaping is correct.

**`frontend/src/pages/ClassroomPage.tsx`** — pass `mode="classic"`.
**`frontend/src/pages/InteractiveSessionPage.tsx`** — pass `mode="interactive"` to the chat WS.
**`frontend/src/pages/ContinuousSessionPage.tsx`**
- Pass `mode="continuous"` to lecture WS URL (`?token=...&mode=continuous`).
- Side-chat WS uses `mode="continuous"` for QA.
- Hide or disable the chat tab if effective `qa_enabled` is false.
- Hide or disable the quiz tab if effective `quiz_enabled` is false.

**`frontend/src/components/QuizPanel.tsx`** (fixes 006, 007)
- Accept a `mode?: "classic" | "continuous" | "interactive"` prop; default to `"classic"` for backward compatibility.
- Pass current `mode` to generate/submit/regenerate calls.
- Send full MCQ objects in `submitQuiz` payload: `{ session_id, mode, answers, questions }`.
- Drop `as any` cast — read `data.attempt_id` directly after type extension.

**`frontend/src/api/quizApi.ts`**
- Add optional `mode` to `generateQuiz`, `submitQuiz`, and `regenerateQuiz`.
- Keep YouTube quiz functions unchanged unless their shared types need optional fields.

**`frontend/src/types/index.ts`**
- `QuizSubmitResponse`: add `attempt_id?: string`.
- `QuizSubmitRequest`: add `mode?: "classic" | "continuous" | "interactive"` and `questions?: QuizQuestion[]`.
- `Course`: add the four optional config fields.
- `UpdateCoursePayload`: extend (above).
- `Session`: keep effective config fields for now because session pages use them.

### Admin course deletion (fix 013)

This needs to be treated as a destructive backend workflow, not just a UI button.

**Behavior**

- Admin can delete a course only after a two-step confirmation.
- Final confirmation requires typing the exact course title.
- Backend must validate the typed confirmation string before deleting.
- A plain course ID delete endpoint is not sufficient for this flow because the guard must survive manual API calls.

**Backend**

**`backend/app/schemas/course.py`**
- Add a `CourseDeleteRequest` schema:
```python
class CourseDeleteRequest(BaseModel):
    confirmation_title: str
```

**`backend/app/api/courses.py`**
- Replace or extend delete semantics so admin deletion requires the confirmation payload.
- Validation:
  - admin only
  - course must exist
  - `confirmation_title` must exactly equal `course.title`
  - otherwise return `400`
- Deletion behavior should remove dependent rows safely:
  - sessions for the course
  - course documents
  - quiz attempts / test results / chat history through session cleanup
  - any ChromaDB embeddings linked to the course's sessions and documents
  - uploaded video/document files on disk where applicable
- Reuse existing session/document cleanup logic where possible instead of duplicating silent partial cleanup.

**Frontend**

**`frontend/src/api/courseApi.ts`**
- Change `deleteCourse()` to send the confirmation payload, not a bare DELETE without body.

**`frontend/src/pages/AdminDashboard.tsx`**
- Add destructive modal state:
  - selected course
  - typed confirmation value
  - submitting state
- Keep the modal separate from inline course controls so accidental clicks cannot immediately delete anything.
- Show the exact course title the admin must type.
- Clear modal state after cancel or successful delete.

### Files to modify

Backend:
- `backend/app/api/sessions.py`
- `backend/app/api/chat.py`
- `backend/app/api/quiz.py`
- `backend/app/api/courses.py`
- `backend/app/api/_mode.py` (new)
- `backend/app/schemas/course.py`
- `backend/app/schemas/session.py`
- `backend/app/db/models.py`
- `backend/app/ai_engine/chains/quiz_chain.py`
- `backend/alembic/versions/7cb861da5064_session_modes_overhaul.py` (patch existing migration for idempotency)
- `backend/alembic/versions/<new>_course_mode_config.py` (new)

Frontend:
- `frontend/src/api/axiosClient.ts`
- `frontend/src/api/courseApi.ts`
- `frontend/src/api/documentsApi.ts`
- `frontend/src/api/chatSocket.ts`
- `frontend/src/api/quizApi.ts`
- `frontend/src/pages/AdminDashboard.tsx`
- `frontend/src/pages/ClassroomPage.tsx`
- `frontend/src/pages/ContinuousSessionPage.tsx`
- `frontend/src/pages/InteractiveSessionPage.tsx`
- `frontend/src/components/QuizPanel.tsx`
- `frontend/src/types/index.ts`

### Reused code / patterns

- Multi-key fan-out: copy pattern from `lecture_chain._retrieve_lecture_context` (`backend/app/ai_engine/chains/lecture_chain.py:19-38`) into `quiz_chain._retrieve_content_for_quiz`.
- Idempotent migration: use SQLAlchemy inspector checks directly in `7cb861da5064` and the new course-config migration.
- Mode-validation: new helper, but pattern matches existing admin-only checks in `delete_session` (`backend/app/api/sessions.py:105-106`).
- Course PUT: `backend/app/api/courses.py` already has `update_course`; extend its payload handling.
- Effective session response: current session pages rely on config fields coming from `SessionResponse`; preserve that shape while changing the source to `Course`.

### Out of scope

- Dropping `Session.session_type` column entirely (defer to cleanup pass).
- Dropping deprecated session-level config columns entirely (defer to cleanup pass).
- Unifying `TestResult` and `QuizAttempt` tables (defer).
- Groq model fallback logic (deferred per user; fix is `.env`).
- ChromaDB telemetry warning (not a blocker).

## Verification

After all changes:

**Database**
```
docker-compose exec backend alembic upgrade head
```
Expect:
- patched `7cb861da5064` migration is safe on both fresh and partially migrated databases
- new migration applies cleanly
- rerunning `alembic upgrade head` is a no-op

Also test on a fresh DB if practical:
```
docker-compose down -v
docker-compose up --build
docker-compose exec backend alembic upgrade head
```

**End-to-end run**
```
docker-compose up --build
```

1. **Login as admin → create course** with all three modes enabled, set `target_duration_mins=15`, `qa_enabled=true`, `quiz_enabled=true`, `admin_instructions="Focus on intuition"`. Save. Reload page — values persist.
2. **Upload a short video** to the course. Wait for ingestion `ready`.
3. **Upload a PDF document** to the same course. Verify upload returns 200 (not 422), document reaches `ready`.
4. **Login as trainee → open course**. Mode picker modal shows three modes.
5. **Classic mode**: video plays, chat answers from RAG, quiz generates and submits. Verify `TestResult` row written.
6. **Continuous mode**: WebSocket connects (no 403), lecture paragraphs stream with audio, side chat works, quiz uses both video + PDF chunks. Verify `QuizAttempt` row written with full `questions` payload (not answer-shaped).
7. **Interactive mode**: chat connects with `mode=interactive`, responses are proactive (`InteractiveChain` style). Verify `QuizAttempt` written.
8. **Quiz adaptive regenerate**: submit a quiz with wrong answers, regenerate adaptive. Verify chunks pulled across video + doc keys.
9. **Delete the session** → no FK error; `QuizAttempt` rows for that session are gone.
10. **Lecture under load**: while a lecture stream is active, send a chat message in another tab. Both progress without one starving the other (smoke test for ISSUE-009 fix).
11. **Server-side config enforcement**:
    - Set `quiz_enabled=false`; direct `/quiz/generate/{session_id}?mode=continuous` should fail cleanly.
    - Set `qa_enabled=false`; continuous side-chat WS should close cleanly.
12. **Disabled mode enforcement**:
    - Remove `interactive` from `enabled_modes`; direct interactive WS with `mode=interactive` should be rejected.

**Targeted backend tests**
```
docker-compose exec backend python -m pytest backend/app/ai_engine/tests/
```
(non-GPU subset still passes per CLAUDE.md note).

**Type check / lint**
```
cd frontend && npx tsc --noEmit && npm run lint
```

**Network tab spot-check (doc upload)**
Confirm `POST /documents/upload` request header is `Content-Type: multipart/form-data; boundary=...` (browser-generated), not `application/json`.

**WebSocket URL spot-check**
Confirm mode is present in runtime URLs:
- classic chat: `/chat/{session_id}?token=...&mode=classic`
- continuous lecture: `/sessions/{session_id}/lecture?token=...&mode=continuous`
- continuous side-chat: `/chat/{session_id}?token=...&mode=continuous`
- interactive chat: `/chat/{session_id}?token=...&mode=interactive`

**Groq model (separate, deferred)**
Set `GROQ_MODEL=<allowed-model>` in `backend/.env`, restart container, re-run classic chat. (Not part of this code plan.)
