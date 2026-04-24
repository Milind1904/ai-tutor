AI TUTOR

Frontend Integration Documentation

Architecture · API Contracts · Security · Implementation Guide

1. Project Overview

The AI Tutor is a Single Page Application (SPA) that serves as the interface for an AI-powered learning platform. It connects trainees to video lectures, a real-time AI tutoring assistant, and AI-generated assessments. Admins manage content, upload videos, and view platform analytics.

1.1 User Roles

Security: Admin accounts are created exclusively via the backend create_admin.py script and are never exposed through any public-facing API endpoint. The signup page only creates trainee accounts.

1.2 Connection Standards

2. Backend API Endpoints

All endpoints except Login and Register require an Authorization: Bearer <token> header. The JWT token is obtained from POST /auth/login and stored in localStorage as a persistence fallback, with Zustand as the primary in-memory store.

2.1 Authentication

Security: POST /auth/login must be sent as application/x-www-form-urlencoded. The field is named 'username' but accepts an email address — this is a FastAPI OAuth2 convention. Never send as JSON or the backend returns 422.

Security: GET /auth/me is called immediately after login and on every app load to re-validate the stored token server-side. This prevents a tampered or expired JWT from granting access. If /auth/me returns 401, the token is wiped and the user is redirected to /login.

2.2 Course & Session Management

Critical: Each session has TWO separate identifiers. session.id is used exclusively for the WebSocket URL and quiz endpoints. session.video_s3_key is used exclusively for GET /admin/stream/{video_s3_key}. Never swap these — the backend will silently 404 or connect to the wrong session.

2.3 Video Upload & Streaming

Note: The upload progress bar is implemented using Axios onUploadProgress callback. Video files are large — without a progress indicator users will refresh and break the upload.

2.4 Real-Time AI Chat (WebSocket)

The WebSocket connection is the core of the classroom experience. It handles both text and voice interactions with the AI tutor.

ws://127.0.0.1:8000/chat/{session_id}?token=<jwt_token>

Security: JWT is passed as a query parameter because the browser WebSocket API does not support custom headers. The backend validates this token before accepting the connection. Always use WSS (not WS) in production so the token is encrypted in transit.

Audio Pipeline: Browser captures mic at 48kHz stereo via MediaRecorder. Frontend resamples to 16kHz Mono WAV using OfflineAudioContext before sending. Backend STT engine (faster-whisper) requires 16kHz — sending raw audio will crash the engine.

2.5 AI Assessments (Quiz)

Critical: correct_answer and user_answer in the quiz submit payload are ZERO-BASED INTEGER INDICES into the options array — not strings. This was a key discrepancy resolved with the backend team. Sending strings will cause silent grading errors.

2.6 Analytics

3. AI Engine Architecture

The AI engine operates entirely on the backend. This section documents its behaviour as it affects frontend design decisions — particularly latency expectations and audio format requirements.

3.1 Capabilities

3.2 Frontend Design Implications

Loading states must account for 1.5s+ RAG latency — show streaming text cursor immediately when WS message arrives

Voice responses take ~2.6s — show a recording indicator while capturing, then a processing state

Audio chunks arrive sentence-by-sentence — AudioPlayer uses a queue to play them sequentially without overlap

The AI answers are grounded in the transcript — it will refuse off-topic questions. This is by design, not a bug

Timestamps from the video player are sent with each text message so the AI knows what part of the lecture the user is watching

4. Frontend Architecture

4.1 Tech Stack

4.2 Directory Structure

src/

types/

index.ts              — Single source of truth for all TypeScript interfaces

api/

axiosClient.ts        — Axios instance with JWT interceptors

authApi.ts            — Login, register, /auth/me

courseApi.ts          — Courses, sessions, upload, stream URL

analyticsApi.ts       — Student and admin analytics

chatSocket.ts         — WebSocket manager class

quizApi.ts            — Quiz generation and submission  [Pending]

store/

authStore.ts          — Zustand auth state

chatStore.ts          — Zustand chat, WS status, audio queue

components/

ProtectedRoute.tsx    — Route guard by role

VideoPlayer.tsx       — Native HTML5 video with timestamp capture  [Pending]

ChatInterface.tsx     — Message bubbles + streaming cursor  [Pending]

VoiceRecorder.tsx     — Push-to-talk + 16kHz resampling  [Pending]

AudioPlayer.tsx       — Base64 audio queue player  [Pending]

QuizEngine.tsx        — MCQ form + countdown timer  [Pending]

pages/

LoginPage.tsx         — Email/password login with validation

SignUpPage.tsx         — Trainee registration with strength meter

ClassroomPage.tsx     — Split-screen video + chat  [Pending]

AdminDashboard.tsx    — Course CRUD + video upload  [Pending]

AdminAnalytics.tsx    — Platform metrics with Recharts  [Pending]

App.tsx                 — Router with all routes and auth init

main.tsx                — React root

4.3 Routing Map

5. Security Implementation

5.1 JWT Token Strategy

Token storage is a critical security decision. The following strategy balances UX (session persistence across page refreshes) with security (protection against XSS and token tampering).

On every app load, the token is read from localStorage and immediately re-validated via GET /auth/me. If validation fails, localStorage is cleared and the user is redirected to /login. The Zustand store is the authoritative source during a session.

5.2 Route Protection

ProtectedRoute.tsx wraps all authenticated routes

While isLoading is true (token validation in flight), a spinner renders instead of redirecting — this prevents authenticated users from seeing /login on page refresh

Role mismatch (trainee accessing /admin/*) redirects to /login, not a 403 page — this avoids leaking route information

The role is confirmed via GET /auth/me on every load — never trusted from localStorage alone

5.3 Input Validation (Auth Forms)

Security: Login error messages are intentionally vague ('Invalid email or password') — never confirming whether the email exists. The signup 409 error ('account already exists') is similarly generic to prevent account enumeration attacks.

Security: The forgot password feature is implemented as a UI placeholder (alert dialog) pending backend SMTP implementation. It requires secure token-based reset flow with expiring tokens to prevent token guessing attacks — not yet available.

5.4 Axios Interceptors

Request interceptor: automatically attaches Authorization: Bearer <token> header to every outgoing request

Response interceptor: on any 401 response, clears localStorage and performs a hard redirect to /login — resets all React state cleanly

This means individual API functions never need to handle 401 manually — it is handled globally

The Axios instance is a singleton — one instance shared across the entire app. Never create a second instance.

6. Implementation Progress

6.1 Completed Files

6.2 Pending Files

7. Key Design Decisions & Discrepancies Resolved

7.1 Discrepancies Resolved With Backend Team

7.2 Open Items & TODOs

TODO: GET /sessions/{session_id} endpoint must be confirmed with the backend team before ClassroomPage is considered production-ready.

TODO: Quiz num_questions query parameter: the AI engine supports configurable question count but the GET /quiz/generate/{session_id} endpoint does not yet expose ?num_questions as a query param. Frontend is built with an optional param ready to uncomment.

TODO: Forgot password: requires backend SMTP integration and secure token-based reset flow. Currently shows an alert placeholder.

TODO: Voice resampling option: frontend resamples to 16kHz Mono WAV before sending. If the backend team updates Whisper to handle variable sample rates, the resampling step in VoiceRecorder.tsx can be removed.

TODO: Admin Dashboard: POST /courses/ and GET /courses/ are confirmed. Verify that the course object returned by the backend includes all fields in the Course interface (id, title, description).

8. Next Steps

Phase 3 — Pages & Components (In Progress)

ClassroomPage.tsx — split-screen layout, session fetch, WebSocket lifecycle

VideoPlayer.tsx — native HTML5 video, HTTP 206, timestamp capture

ChatInterface.tsx — message bubbles, streaming cursor, send input

VoiceRecorder.tsx — push-to-talk, 16kHz resampling pipeline, WAV encoding

AudioPlayer.tsx — Base64 decode, sequential audio queue, memory cleanup

AdminDashboard.tsx — course CRUD table, video upload with progress bar

AdminAnalytics.tsx — Recharts charts for global metrics

Phase 5 — Quiz (Saved for Last)

quizApi.ts — generateQuiz(), submitQuiz() with integer indices

QuizEngine.tsx — MCQ renderer, 10-minute countdown, auto-submit

Polish Phase

Mobile responsiveness — chat must not cover video on small screens

Error boundaries — graceful fallback for component crashes

Toast notifications — reconnecting alerts, quiz submission feedback

Latency check — all buttons must respond within 200ms visually

Production URLs — swap 127.0.0.1 for environment variables (VITE_API_URL, VITE_WS_URL)

WSS in production — WebSocket must use wss:// not ws:// over HTTPS

Frontend Dockerfile — already created for Docker Compose integration