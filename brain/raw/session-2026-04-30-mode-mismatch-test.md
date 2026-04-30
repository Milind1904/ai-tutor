# Session Log — 2026-04-30 — Mode Mismatch Test After Pipeline Overhaul

## Context

After the session modes overhaul, a 3 hour machine learning video was uploaded from the admin side to test the three trainee modes:

- Classic
- Continuous Tutorial
- Interactive Session

Classic mode worked. The new modes did not behave correctly.

## Observed Behavior

### Classic mode works

The trainee opened the uploaded session in classic mode. Backend logs showed the expected classic pipeline:

```text
WebSocket /chat/096c74c6-cef8-4fe0-a5da-25357030ea4e?... [accepted]
Retrieving context for: what is this video about??...
Retrieved 5 chunks
HTTP Request: POST https://api.groq.com/openai/v1/chat/completions "HTTP/1.1 200 OK"
TTS complete
```

Follow-up prompts also worked:

```text
Retrieving context for: list the topics covered in this lecture...
Retrieved 5 chunks
HTTP/1.1 200 OK
```

and:

```text
Retrieving context for: explain neural networks to me...
Retrieved 5 chunks
HTTP/1.1 200 OK
```

This confirms that upload, transcript processing, ChromaDB retrieval, Groq, and TTS are working for the classic path.

### Continuous mode fails immediately

When the same uploaded session was opened in Continuous Tutorial mode, the lecture WebSocket was rejected:

```text
WebSocket /sessions/096c74c6-cef8-4fe0-a5da-25357030ea4e/lecture?... 403
connection rejected (403 Forbidden)
connection closed
```

The backend rejected the connection before lecture generation started.

## Root Cause

The frontend mode chooser is course-level, but backend execution is still session-level.

The trainee dashboard allows mode selection based on:

- `Course.enabled_modes`

Relevant file:

- `frontend/src/pages/TraineeDashboard.tsx`

But the backend checks:

- `Session.session_type`

Relevant files:

- `backend/app/api/sessions.py`
- `backend/app/api/chat.py`

### Continuous route gate

`backend/app/api/sessions.py` rejects the lecture WebSocket unless the session row is explicitly marked continuous:

```python
if not session_record or session_record.session_type != "continuous":
    await websocket.close(code=1008, reason="Not a continuous session")
    return
```

The observed `403 Forbidden` comes from this rejection path.

### Session creation does not persist mode fields

`backend/app/api/sessions.py#create_session()` currently saves only:

```python
course_id
video_s3_key
title
```

It does not save the new overhaul fields:

```text
session_type
target_duration_mins
qa_enabled
quiz_enabled
admin_instructions
```

So newly uploaded video sessions default to:

```text
session_type = classic
```

This is why the classic path works and the continuous path is rejected.

### Interactive mode likely has the same mismatch

`backend/app/api/chat.py` only uses the interactive chain if:

```python
is_interactive = session_record.session_type == "interactive"
```

For newly uploaded sessions, `session_type` remains `classic`, so the interactive page can connect to `/chat/{session_id}` but will use classic RAG behavior instead of `InteractiveChain`.

## Conclusion

This is not a Groq, ChromaDB, or video processing failure. The backend data model and frontend mode selection are out of sync:

- Frontend: "This course supports these modes; choose one now."
- Backend: "This exact session row has one stored mode."

The uploaded test session is a classic session in the database, even when the frontend routes it to continuous or interactive pages.

## Fix Direction Later

Pick one product model and align the implementation:

1. **Course-level runtime mode selection**
   - Keep one uploaded session.
   - Let the frontend route include the selected mode.
   - Backend lecture/chat endpoints should accept the requested mode and validate it against `Course.enabled_modes`, not `Session.session_type`.

2. **Per-session mode records**
   - Create separate session rows for classic, continuous, and interactive variants.
   - Persist `session_type`, duration, Q&A, quiz, and admin instructions at upload/config time.
   - Frontend should route to the session row matching the selected mode.

Until this is resolved, classic mode is the reliable path. Continuous and interactive will remain inconsistent for newly uploaded sessions.
