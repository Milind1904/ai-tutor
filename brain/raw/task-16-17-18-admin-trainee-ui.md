# Tasks 16, 17, 18: DocumentUpload + Admin UI + Trainee Routing — Log

**Date:** 2026-04-30
**Base SHA:** 0eb83e1
**Final SHA:** c0f5363

## What Was Done

### Task 16 — DocumentUpload component
- Created `frontend/src/components/DocumentUpload.tsx`:
  - Lists documents via `listDocuments(courseId)` on mount
  - Polling every 5s while any doc is `processing`, clears when all ready, fires `onDocumentReady` callback
  - Hidden file input trigger for PDF/PPT upload
  - Status badges: processing (yellow), ready (green), error (red)
  - Delete button per document

### Task 17 — Admin UI + Backend
- Modified `backend/app/schemas/course.py`:
  - Added `CourseUpdate` schema with optional `title`, `description`, `enabled_modes`
  - Added `enabled_modes: Optional[List[str]]` to `CourseResponse`
- Modified `backend/app/api/courses.py`:
  - Added `PUT /{course_id}` endpoint — admin only, partial update, returns updated course dict
- Modified `frontend/src/pages/AdminDashboard.tsx`:
  - Added `axiosClient` and `DocumentUpload` imports
  - Added enabled_modes toggle buttons per course (classic/continuous/interactive)
  - PUT `/courses/{id}` on toggle, updates local state
  - Added Course Documents section at bottom of each course card

### Task 18 — Trainee Mode Selector + Routes
- Modified `frontend/src/pages/TraineeDashboard.tsx`:
  - Added `modeModal` state and `navigateToMode(session, mode)` helper
  - Session onClick: single-mode → direct navigate, multi-mode → shows modal
  - Mode picker modal with descriptions for each mode
- Modified `frontend/src/App.tsx`:
  - Added `ContinuousSessionPage` and `InteractiveSessionPage` imports
  - Added routes `/session/:sessionId/continuous` and `/session/:sessionId/interactive` under trainee ProtectedRoute

## Spec Compliance

✅ All requirements met for Tasks 16, 17, 18

## Code Quality

✅ TypeScript: zero errors
✅ Backend syntax check: OK

## Commits

- `101ccec` — `feat: DocumentUpload component with polling for processing status`
- `4702b91` — `feat: course PUT endpoint + enabled_modes in CourseResponse schema`
- `e1c2c5b` — `feat: admin UI — enabled_modes toggle per course + document upload section`
- `c0f5363` — `feat: trainee mode selector modal + routes for continuous/interactive sessions`
