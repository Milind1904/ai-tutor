# Session - 2026-04-30 - Lecture Access Gap

## Summary

Document uploads are now processing successfully, but that does not make a course launchable in `classic`, `continuous`, or `interactive` mode by itself.

The current product behavior still requires a real `Session` row for any lecture page to open. PDFs/PPTs are attached to a `Course` as knowledge sources only; they do not create a launchable lecture session.

## Confirmed live state

Query used against the live DB:

```sql
select
  c.id as course_id,
  c.title as course_title,
  c.enabled_modes,
  s.id as session_id,
  s.title as session_title,
  s.video_s3_key,
  s.transcript_text_id
from courses c
left join sessions s on s.course_id = c.id
order by c.title, s.title nulls last;
```

Result summary:

- `Cloud Computing`:
  - `enabled_modes = {classic}`
  - no `sessions` rows
- `Deep Learning`:
  - `enabled_modes = {classic}`
  - no `sessions` rows
- `Intro to Cloud Computing`:
  - `enabled_modes = {classic}`
  - no `sessions` rows
- `Smoke Course`:
  - no `sessions` rows
- `WS Smoke`:
  - no `sessions` rows
- `Intro to Machine Learning`:
  - `enabled_modes = {classic,continuous,interactive}`
  - has one real session:
    - `096c74c6-cef8-4fe0-a5da-25357030ea4e`
    - `video_s3_key = 542c7db6-4f77-4a40-9bee-a82182f56f3f.mp4`
    - `transcript_text_id = 542c7db6-4f77-4a40-9bee-a82182f56f3f`

## Why lecture access still fails

### 1. Documents do not create sessions

The trainee launch flow is session-driven, not course-document-driven.

- `frontend/src/components/DocumentUpload.tsx` uploads docs only
- `frontend/src/pages/TraineeDashboard.tsx` launches from `sessions`
- `frontend/src/pages/ClassroomPage.tsx` expects a session with `video_s3_key`
- `frontend/src/pages/ContinuousSessionPage.tsx` and `frontend/src/pages/InteractiveSessionPage.tsx` also require `session.id`

This means:

- processed PDFs/PPTs improve retrieval context
- but they do not create anything the trainee can click into unless a `Session` already exists

### 2. Most affected courses are still classic-only and sessionless

The courses where docs were uploaded do not currently have:

- a lecture `Session`
- a `video_s3_key`
- a `transcript_text_id`
- continuous/interactive enabled

So even after documents become `ready`, there is still nothing launchable for those courses.

### 3. The browser is still requesting deleted session IDs

Backend logs still show repeated `404` requests for stale session IDs:

- `b9e9ebee-05b7-403c-8a41-5512d2ac6937`
- `a8f66e32-7972-436d-9b9c-9dad18b59377`

That indicates some of the observed “cannot access lecture” failures are stale browser routes or tabs, not current live sessions.

## What this means

The runtime fixes already made are working:

- processed documents become `ready`
- continuous lecture websocket works for the real machine-learning session
- interactive websocket works for the real machine-learning session

The remaining gap is product behavior:

- document-backed courses without videos are not launchable
- the app still assumes lecture access starts from a `Session`

## Follow-up work needed

### Option A - Keep current model

Require admins to upload a video and create a session for every launchable course.

This is the smallest behavior surface, but it means documents alone are never enough.

### Option B - Add document-backed sessions

Allow admins to create a launchable `Session` from course documents even when there is no video.

That would require:

- defining a session UX for “documents only”
- allowing `classic` to render without video or adding a separate document-mode session page
- making continuous/interactive modes operate from document keys only
- updating trainee dashboard language so document-only sessions are clearly launchable

## Recommendation

Treat this as a missing feature, not just a runtime bug:

- either enforce “no lecture without a session/video”
- or implement document-backed sessions explicitly

Right now the app is in the middle: documents process correctly, but the trainee launch model still depends on sessions that were never created.
