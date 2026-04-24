# AI Tutor

An AI-powered learning platform where admins upload lecture videos and trainees interact with a real-time AI tutoring assistant via text or voice. The AI answers questions grounded in the lecture transcript (RAG) and generates session-specific quizzes.

## Features

- **Video lectures** — HTTP range-request streaming, JWT-authenticated
- **AI chat** — real-time WebSocket, streaming text + TTS audio responses
- **Voice input** — push-to-talk with in-browser 16 kHz resampling for Whisper STT
- **Quizzes** — AI-generated MCQs from lecture content, graded and persisted
- **Admin dashboard** — course/session CRUD, video upload with progress bar
- **Analytics** — platform-wide and per-trainee metrics

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS v4, Zustand, Axios |
| Backend | FastAPI (Python 3.11), SQLAlchemy, Alembic |
| Database | PostgreSQL 15 |
| Vector DB | ChromaDB (local) |
| AI / LLM | Groq (Llama 3.1), sentence-transformers embeddings |
| STT | faster-whisper |
| TTS | Edge-TTS |
| Audio | FFmpeg, PyAV |
| Containers | Docker, Docker Compose |

## Prerequisites

- Docker + Docker Compose (recommended), **or** Python 3.11 + Node 20+ for manual setup
- NVIDIA GPU + NVIDIA Container Toolkit (optional — used for Whisper inference)
- A [Groq API key](https://console.groq.com)

## Quick Start (Docker)

```bash
# 1. Clone
git clone <repo-url>
cd ai-tutor

# 2. Configure environment
cp backend/.env.example backend/.env
# Edit backend/.env — set SECRET_KEY and GROQ_API_KEY (see Environment Variables)

# 3. Build and start all services
docker-compose up --build
```

Services:

| Service | URL |
|---------|-----|
| Frontend | http://localhost:5173 |
| Backend API | http://localhost:8000 |
| API Docs | http://localhost:8000/docs |
| PostgreSQL | localhost:5432 |

## Manual Setup

### Backend

```bash
# Create and activate a conda environment (Python 3.11 recommended)
conda create -n ai-tutor python=3.11
conda activate ai-tutor

# Install dependencies
cd backend
pip install -r requirements.txt

# Fix ChromaDB (run once after first install)
cd ..
python scripts/fix_chromadb.py

# Verify AI environment
python backend/app/ai_engine/tests/check_environment.py

# Configure environment
cp backend/.env.example backend/.env
# Edit backend/.env

# Initialize the database
python backend/init_db.py

# Create the first admin account
python backend/create_admin.py

# Start the backend
cd backend
python -m uvicorn app.main:app --reload
# Runs on http://localhost:8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
# Runs on http://localhost:5173
```

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Example |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://postgres:postgres@localhost:5432/ai_tutor` |
| `SECRET_KEY` | JWT signing secret (generate with `openssl rand -hex 32`) | `abc123...` |
| `GROQ_API_KEY` | Groq API key for LLM and STT | `gsk_...` |

### Frontend (`frontend/.env`)

| Variable | Description | Default |
|----------|-------------|---------|
| `VITE_API_URL` | Backend REST base URL | `http://127.0.0.1:8000` |
| `VITE_WS_URL` | Backend WebSocket base URL | `ws://127.0.0.1:8000` |

## User Roles

| Role | Created via | Access |
|------|-------------|--------|
| `admin` | `python backend/create_admin.py` | Upload videos, manage courses, view analytics |
| `trainee` | Signup page (`/signup`) | Watch lectures, chat with AI, take quizzes |

> Admin accounts are **never** created through the public API. The `/signup` endpoint always creates `trainee` accounts.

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
│   ├── alembic/          # Database migrations
│   ├── init_db.py        # One-time DB initialization
│   └── create_admin.py   # Admin account creation
├── frontend/
│   └── src/
│       ├── api/          # Axios client, WebSocket manager, API functions
│       ├── components/   # VideoPlayer, ChatInterface, VoiceRecorder, QuizPanel
│       ├── pages/        # LoginPage, TraineeDashboard, ClassroomPage, AdminDashboard
│       ├── store/        # Zustand: auth state, chat state
│       └── types/        # TypeScript interfaces (single source of truth)
├── brain/wiki/           # Project documentation and plans
├── scripts/              # Utility scripts
└── docker-compose.yml
```

## Running Tests

```bash
# Full AI pipeline test
python backend/app/ai_engine/tests/test_full_pipeline.py

# Individual component tests
python -m pytest backend/app/ai_engine/tests/

# Environment verification
python backend/app/ai_engine/tests/check_environment.py

# Frontend lint
cd frontend && npm run lint
```

## GPU Support

Faster-Whisper uses GPU for inference when available. To enable:

1. Install [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html)
2. Uncomment the `deploy` block in `docker-compose.yml`:

```yaml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: all
          capabilities: [gpu]
```

## Production Notes

- Set `VITE_API_URL` and `VITE_WS_URL` to your production domain
- Use `wss://` (not `ws://`) for WebSocket connections over HTTPS
- Replace `SECRET_KEY` with a cryptographically random value
- Update CORS origins in `backend/app/main.py` to your production frontend URL
- Run behind an NGINX reverse proxy with TLS termination

## License

MIT
