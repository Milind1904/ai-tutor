# Plan: Processing Status, Student Access Gating & Session Delete

## Context

Three related gaps exist in the current admin/student flow:

1. **Admin sees no live feedback** after uploading a video. The "Processing" badge is static — it never auto-updates to "Ready" without a page refresh, even though `ai_tasks.py` now sets `transcript_text_id` on completion.

2. **Students can access unprocessed sessions** — the ClassroomPage loads regardless of whether the pipeline has finished. Chat returns 0 chunks, quiz fails with 500. No useful error is shown.

3. **No delete option** for sessions/videos in the admin. Even for testing, there's no way to remove a broken or unwanted session.

---

## Scope

### Step 1 — Copy plan to brain/wiki
Write this plan to `/home/abhinav/Documents/ai-tutor/brain/wiki/plan-processing-status-gating-delete.md`.

---

### Step 2 — Backend: `DELETE /sessions/{session_id}`

**File:** `backend/app/api/sessions.py`

Add admin-only `DELETE /{session_id}` endpoint that:
1. Loads the Session row; 404 if not found
2. 403 if caller is not admin
3. Deletes ChromaDB embeddings for `video_s3_key.split(".")[0]` (filter by `session_id` metadata)
4. Deletes `.mp4` and `.wav` files from `uploads/videos/` (skip silently if missing)
5. Deletes `ChatHistory` rows for this session
6. Deletes `TestResult` rows for this session
7. Deletes the `Session` row
8. Returns HTTP 204

**ChromaDB delete pattern** (reuse existing client setup from `embedder.py`):
```python
client = chromadb.PersistentClient(path="./chroma_data")
col = client.get_collection("lecture_transcripts")
ids = col.get(where={"session_id": chroma_key})["ids"]
if ids:
    col.delete(ids=ids)
```

---

### Step 3 — Backend: Guard chat + quiz on unprocessed sessions

**File:** `backend/app/api/chat.py` — WebSocket handler  
After loading `session_record`, before entering the message loop, add:
```python
if not session_record or not session_record.transcript_text_id:
    await websocket.close(code=1008, reason="Session not ready")
    return
```

**File:** `backend/app/api/quiz.py` — `GET /generate/{session_id}`  
After loading `session_row`, add:
```python
if not session_row.transcript_text_id:
    raise HTTPException(status_code=423, detail="Session is still processing. Try again once it is ready.")
```

---

### Step 4 — Frontend API: `deleteSession`

**File:** `frontend/src/api/courseApi.ts`

Add:
```typescript
export async function deleteSession(sessionId: string): Promise<void> {
  await axiosClient.delete(`/sessions/${sessionId}`);
}
```

---

### Step 5 — Frontend: Admin Dashboard — delete button + auto-poll

**File:** `frontend/src/pages/AdminDashboard.tsx`

#### 5a — Auto-poll for processing sessions
- After `load()` completes, check if any session in state has `!transcript_text_id`
- If yes, start a `setInterval` polling every **5 seconds** that re-fetches sessions for affected courses only (call `getSessionsByCourse(courseId)` per processing course, not full `load()`)
- When all sessions for a course become ready, clear the interval
- Use a `useRef` to hold the interval id and `useEffect` cleanup to cancel on unmount

#### 5b — Processing badge: spinner
Replace the static yellow "Processing" chip with a spinner + label:
```tsx
<span className="flex items-center gap-1 text-xs text-yellow-400 bg-yellow-400/10 px-2 py-0.5 rounded-full shrink-0">
  <svg className="w-3 h-3 animate-spin" .../>
  Processing
</span>
```

#### 5c — Delete button on each session row
Add a trash icon button next to each session. On click:
- Show `window.confirm("Delete this session? This cannot be undone.")` 
- Call `deleteSession(session.id)`
- On success: remove session from local state + `toast.success("Session deleted.")`
- On error: `toast.error("Could not delete session.")`

Processing sessions can still be deleted (useful for cancelling stuck uploads). The backend will clean up whatever partial data exists.

---

### Step 6 — Frontend: ClassroomPage — access gate

**File:** `frontend/src/pages/ClassroomPage.tsx`

After `getSessionById()` resolves, check `session.transcript_text_id`:

- **If null/undefined**: render a "Not Ready" waiting screen instead of the classroom:
  - Show spinner + message: "This session is still being processed. It will be ready shortly."
  - Poll `getSessionById(sessionId)` every **10 seconds**
  - When `transcript_text_id` becomes non-null, re-render the full classroom automatically (no manual refresh needed)
  - Show estimated context: "Large videos can take 15–30 minutes."
  
- **If set**: render the classroom as normal (no change to existing logic)

This means the student URL still works — they just see a waiting screen until the pipeline finishes, then the classroom loads automatically.

---

## Files Modified

| File | Change |
|------|--------|
| `backend/app/api/sessions.py` | Add `DELETE /{session_id}` |
| `backend/app/api/chat.py` | Guard WebSocket on unprocessed session |
| `backend/app/api/quiz.py` | Guard quiz generation on unprocessed session |
| `frontend/src/api/courseApi.ts` | Add `deleteSession()` |
| `frontend/src/pages/AdminDashboard.tsx` | Auto-poll + spinner badge + delete button |
| `frontend/src/pages/ClassroomPage.tsx` | Not-ready waiting screen with auto-poll |
| `brain/wiki/plan-processing-status-gating-delete.md` | This plan (copy) |

**No DB migration needed** — `transcript_text_id` already exists and is already set correctly.

---

## Verification

1. Upload a short video as admin → badge shows spinner "Processing"
2. Wait for pipeline to finish → badge auto-flips to "Ready" without page refresh
3. While processing: open session as student → see "Still processing" waiting screen
4. After pipeline finishes: waiting screen auto-redirects to classroom
5. While processing: quiz generate endpoint returns 423 (check with curl or network tab)
6. While processing: WebSocket closes immediately with code 1008
7. Delete a session → row disappears from admin list; video/wav files deleted from disk; ChromaDB embeddings gone; re-visiting the session URL returns 404
8. `npm run lint` + `npx tsc --noEmit` pass
