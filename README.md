# AI Tutor

An AI-powered learning platform where admins upload lecture videos and trainees interact with a real-time AI tutoring assistant via text or voice. The AI answers questions grounded in the lecture transcript (RAG) and generates session-specific quizzes.

## Features

- **Video lectures** — HTTP range-request streaming, JWT-authenticated
- **AI chat** — real-time WebSocket, streaming text + TTS audio responses
- **Voice input** — push-to-talk with in-browser 16 kHz resampling for Whisper STT
- **Quizzes** — AI-generated MCQs from lecture content, graded and persisted
- **YouTube learning** — submit any YouTube URL; AI fetches/transcribes the video and lets you chat or quiz about it
- **Admin dashboard** — course/session CRUD, video upload with progress bar
- **Analytics** — platform-wide and per-trainee metrics

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, Zustand, Axios |
| Backend | FastAPI (Python 3.11), SQLAlchemy |
| Database | PostgreSQL 15 |
| Vector DB | ChromaDB (local) |
| AI / LLM | Groq (Llama 3.3 70B), sentence-transformers embeddings |
| STT | faster-whisper (chunked for long audio) |
| TTS | Edge-TTS |
| Audio | FFmpeg, PyAV |
| YouTube | youtube-transcript-api, yt-dlp |

## Running the Project

### Prerequisites

- Python 3.11 (conda recommended)
- Node.js 20+
- PostgreSQL running locally
- A [Groq API key](https://console.groq.com)

### 1. Start PostgreSQL

```bash
sudo systemctl start postgresql
```

Create the database (first time only):

```bash
sudo -u postgres psql -c "CREATE DATABASE ai_tutor;"
```

### 2. Backend — First-time setup

Run these once when setting up for the first time:

```bash
# From repo root
conda activate ai-backend

pip install -r backend/requirements.txt

python scripts/fix_chromadb.py           # fixes ChromaDB compatibility

cp backend/.env.example backend/.env     # then edit backend/.env with your keys

python backend/init_db.py                # creates all DB tables`

python backend/create_admin.py           # creates admin@example.com / admin123
```

### 3. Start the Backend

```bash
conda activate ai-backend
cd backend
python -m uvicorn app.main:app --reload
# API runs at http://localhost:8000
# Docs at  http://localhost:8000/docs
```

### 4. Start the Frontend

Open a second terminal:

```bash
cd frontend
npm install          # first time only
npm run dev
# App runs at http://localhost:5173
```

### 5. Log in

| Role | Email | Password |
|------|-------|----------|
| Admin | admin@example.com | admin123 |
| Trainee | register at `/signup` | — |

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://postgres:postgres@localhost:5432/ai_tutor` |
| `SECRET_KEY` | JWT signing secret (generate with `openssl rand -hex 32`) | `abc123...` |
| `GROQ_API_KEY` | Groq API key for LLM and STT | `gsk_...` |
| `FRONTEND_URL` | CORS allowed origin (change in production) | `http://localhost:5173` |

### Frontend (`frontend/.env`)

| Variable | Description | Default |
|----------|-------------|---------|
| `VITE_API_URL` | Backend REST base URL | `http://127.0.0.1:8000` |
| `VITE_WS_URL` | Backend WebSocket base URL | `ws://127.0.0.1:8000` |

---

## User Roles

| Role | Created via | Access |
|------|-------------|--------|
| `admin` | `python backend/create_admin.py` | Upload videos, manage courses, view analytics |
| `trainee` | Signup page (`/signup`) | Watch lectures, chat with AI, take quizzes |

> Admin accounts are **never** created through the public API. The `/signup` endpoint always creates `trainee` accounts.

---

## Architecture

```
Admin uploads video
    └─ Backend stores file locally
    └─ Background task:
        FFmpeg → audio extraction
        faster-whisper → transcript
        sentence-transformers → embeddings → ChromaDB

Trainee opens session
    └─ HTTP 206 range request → video stream (JWT token as query param)
    └─ WebSocket /chat/{session_id}?token=<jwt>
        ├─ Text message → RAG (ChromaDB) → Groq LLM → streamed text + Edge-TTS audio
        └─ Voice message → 16kHz WAV → faster-whisper STT → same RAG pipeline
    └─ Quiz: GET /quiz/generate/{session_id} → LLM MCQ generation → POST /quiz/submit

Trainee submits YouTube URL
    └─ POST /youtube/sessions → extract video_id, create YouTubeSession (status=processing)
    └─ Background task:
        youtube-transcript-api → captions (fast path)
        yt-dlp --write-auto-subs → VTT subtitles, no audio (fallback)
        yt-dlp audio + faster-whisper → full transcription (last resort, ≤2h videos only)
        sentence-transformers → embeddings → ChromaDB (key: yt_{session_id})
        YouTubeSession.status → "ready"
    └─ Frontend polls GET /youtube/sessions/{id} every 10s → auto-transitions on ready
    └─ WebSocket /youtube/ws/{session_id} → same RAG pipeline as lecture sessions
    └─ Quiz: GET /youtube/quiz/{session_id} → MCQ generation → POST /youtube/quiz/submit
```

### Directory Structure

```
ai-tutor/
├── backend/
│   ├── app/
│   │   ├── api/          # REST + WebSocket endpoints
│   │   ├── ai_engine/
│   │   │   ├── chains/   # RAG chain, quiz chain
│   │   │   ├── ingestion/# Audio extraction, transcription, embedding
│   │   │   ├── voice/    # STT (Whisper), TTS (Edge-TTS), orchestrator
│   │   │   └── prompts/  # System prompts
│   │   ├── core/         # Config, JWT security
│   │   ├── db/           # SQLAlchemy models, session
│   │   └── services/     # Video service, auth service, AI tasks
│   ├── init_db.py        # One-time DB initialization
│   └── create_admin.py   # Admin account creation
├── frontend/
│   └── src/
│       ├── api/          # Axios client, WebSocket manager, API functions, youtubeApi
│       ├── components/   # VideoPlayer, ChatInterface, VoiceRecorder, QuizPanel
│       ├── pages/        # LoginPage, TraineeDashboard, ClassroomPage, AdminDashboard, YouTubeDashboard, YouTubePage
│       ├── store/        # Zustand: auth state, chat state
│       └── types/        # TypeScript interfaces (single source of truth)
├── brain/
│   ├── raw/              # Session logs (one file per session)
│   └── wiki/             # Project documentation and plans
├── scripts/              # Utility scripts
└── docker-compose.yml    # For production deployment only
```

---

## Running Tests

```bash
# Environment check
python backend/app/ai_engine/tests/check_environment.py

# Full AI pipeline
python backend/app/ai_engine/tests/test_full_pipeline.py

# Individual components
python -m pytest backend/app/ai_engine/tests/

# Frontend lint + type check
cd frontend && npm run lint && npx tsc --noEmit
```

---

## Production Deployment (Docker)

For production only. Not needed for local development.

```bash
cp backend/.env.example backend/.env
# Set SECRET_KEY, GROQ_API_KEY, FRONTEND_URL in backend/.env
docker-compose up --build
```

GPU support: uncomment the `deploy` block in `docker-compose.yml` after installing [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html).

Production checklist:
- Set `VITE_API_URL` / `VITE_WS_URL` to your domain
- Use `wss://` for WebSocket over HTTPS
- Run behind NGINX with TLS termination

---

## License

MIT
