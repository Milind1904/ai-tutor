# AI Tutor

An AI-powered learning platform where admins upload lecture videos and trainees interact with a real-time AI tutoring assistant via text or voice. The AI answers questions grounded in lecture transcripts (RAG) and generates session-specific quizzes. Supports three session modes and PDF/PPT document ingestion.

## Features

- **Classic mode** — watch a lecture video with live AI chat (text or voice) and quizzes
- **Continuous Tutorial mode** — AI avatar delivers a generated lecture (audio + waveform animation) from course material; trainees ask text questions in a side tab
- **Interactive mode** — back-and-forth voice/text conversation with a proactive AI tutor that asks follow-up questions
- **Document ingestion** — admins upload PDF or PPT/PPTX files; background pipeline extracts text and adds it to the knowledge base
- **Adaptive quizzes** — AI-generated MCQs; after completion, regenerate fresh questions or focus on weak areas
- **YouTube learning** — submit any YouTube URL; AI fetches/transcribes the video and lets you chat or quiz about it
- **Admin dashboard** — course/session CRUD, video upload, document upload, per-course mode toggles
- **Analytics** — platform-wide and per-trainee metrics

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, Zustand, Axios |
| Backend | FastAPI (Python), SQLAlchemy, Alembic |
| Database | PostgreSQL 15 |
| Vector DB | ChromaDB (local) |
| AI / LLM | Groq (Llama 3.3 70B), sentence-transformers embeddings |
| STT | faster-whisper (chunked for long audio) |
| TTS | Edge-TTS |
| Audio | FFmpeg, PyAV |
| Documents | pymupdf (PDF), python-pptx (PPT/PPTX) |
| YouTube | youtube-transcript-api, yt-dlp |

## Running the Project

### Docker (recommended)

```bash
# 1. Copy and fill in your API keys
cp backend/.env.example backend/.env
# Set SECRET_KEY, GROQ_API_KEY in backend/.env

# 2. Build and start
docker-compose up --build
# PostgreSQL :5432 · FastAPI :8000 · Vite :5173

# 3. Run the DB migration (first time, or after pulling new commits)
docker-compose exec backend alembic upgrade head

# 4. Create the admin account (first time only)
docker-compose exec backend python init_db.py
docker-compose exec backend python create_admin.py
```

Open http://localhost:5173

### Manual (local dev)

**Prerequisites:** Python 3.11+, Node.js 20+, PostgreSQL running locally, Groq API key.

```bash
# Backend
cp backend/.env.example backend/.env   # fill in DATABASE_URL, SECRET_KEY, GROQ_API_KEY
pip install -r backend/requirements.txt
python backend/init_db.py
alembic upgrade head                   # run from backend/ directory
python backend/create_admin.py
cd backend && python -m uvicorn app.main:app --reload   # :8000

# Frontend (separate terminal)
cd frontend && npm install && npm run dev   # :5173
```

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string — e.g. `postgresql://postgres:postgres@localhost:5432/ai_tutor` |
| `SECRET_KEY` | JWT signing secret — generate with `openssl rand -hex 32` |
| `GROQ_API_KEY` | Groq API key (`gsk_...`) |
| `FRONTEND_URL` | CORS allowed origin — default `http://localhost:5173` |

### Frontend (`frontend/.env`)

| Variable | Default |
|----------|---------|
| `VITE_API_URL` | `http://127.0.0.1:8000` |
| `VITE_WS_URL` | `ws://127.0.0.1:8000` |

---

## User Roles

| Role | Created via | Access |
|------|-------------|--------|
| `admin` | `python backend/create_admin.py` | Upload videos/documents, manage courses, configure modes, view analytics |
| `trainee` | Signup page (`/signup`) | Choose session mode, learn, quiz |

> Admin accounts are never created through the public API. `/signup` always creates `trainee` accounts.

---

## Architecture

### Session Modes

```
Classic:       Trainee watches video + chats with AI (RAG over transcript)
                └─ /classroom/:sessionId

Continuous:    AI generates a live lecture from course material
                └─ WebSocket /sessions/{id}/lecture
                    LLM streams paragraphs → Edge-TTS per paragraph → client plays sequentially
                └─ /session/:sessionId/continuous

Interactive:   Trainee asks questions; AI answers with proactive follow-ups
                └─ WebSocket /chat/{id}  (session_type=interactive → InteractiveChain)
                └─ /session/:sessionId/interactive
```

### Background Pipelines

```
Video upload (admin)
    └─ FFmpeg → audio → faster-whisper → sentence-transformers → ChromaDB
       ChromaDB key: {video_stem}

Document upload (admin)  [PDF / PPT / PPTX]
    └─ pymupdf / python-pptx → page text → fake timestamps → chunk → embed → ChromaDB
       ChromaDB key: doc_{document_id}

YouTube URL (trainee)
    └─ youtube-transcript-api (fast) → yt-dlp subtitles → yt-dlp audio + Whisper (fallback)
       ChromaDB key: yt_{youtube_session_id}
```

### Knowledge Base Lookup

All session types query ChromaDB using the **session's video key** plus any **attached course documents** (`doc_{id}`). The lecture and interactive chains fan out across all keys and merge results.

---

## Directory Structure

```
ai-tutor/
├── backend/
│   ├── app/
│   │   ├── api/              # REST + WebSocket endpoints
│   │   │   ├── chat.py       # /chat WS — routes classic → RAGChain, interactive → InteractiveChain
│   │   │   ├── sessions.py   # session CRUD + /sessions/{id}/lecture WS
│   │   │   ├── documents.py  # /documents upload/list/delete
│   │   │   ├── quiz.py       # generate, submit, regenerate (fresh + adaptive)
│   │   │   └── courses.py    # course CRUD + PUT for enabled_modes
│   │   ├── ai_engine/
│   │   │   ├── chains/       # rag_chain, quiz_chain, lecture_chain, interactive_chain
│   │   │   ├── ingestion/    # audio extraction, Whisper, ChromaDB embedding
│   │   │   ├── voice/        # STT (Whisper), TTS (Edge-TTS), orchestrator
│   │   │   └── prompts/      # tutor, lecture, interactive system prompts
│   │   ├── db/               # SQLAlchemy models (User, Course, Session, Document, QuizAttempt, …)
│   │   └── services/         # video tasks, document_tasks, youtube_tasks, auth
│   └── alembic/              # DB migrations
├── frontend/
│   └── src/
│       ├── api/              # axiosClient, chatSocket, quizApi, documentsApi, youtubeApi
│       ├── components/       # QuizPanel, AvatarPlayer, DocumentUpload, ProtectedRoute
│       ├── pages/            # ClassroomPage, ContinuousSessionPage, InteractiveSessionPage,
│       │                     # TraineeDashboard, AdminDashboard, YouTubeDashboard, YouTubePage
│       ├── store/            # Zustand: auth, chat
│       └── types/            # TypeScript interfaces (single source of truth)
├── brain/
│   └── raw/                  # Per-task implementation logs
└── docker-compose.yml
```

---

## Running Tests

```bash
# New unit tests (no external deps needed)
python -m pytest backend/app/ai_engine/tests/test_document_ingestion.py \
                  backend/app/ai_engine/tests/test_lecture_chain.py -v

# Full AI pipeline (requires running backend + ChromaDB)
python backend/app/ai_engine/tests/test_full_pipeline.py

# Frontend type check + lint
cd frontend && npx tsc --noEmit && npm run lint
```

Note: tests requiring `torch`, `edge_tts`, `faster_whisper` only run inside Docker (GPU deps).

---

## Production Deployment

GPU support: uncomment the `deploy` block in `docker-compose.yml` after installing [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/install-guide.html).

Production checklist:
- Set `VITE_API_URL` / `VITE_WS_URL` to your domain
- Use `wss://` for WebSocket over HTTPS
- Run `alembic upgrade head` after every deploy
- Run behind NGINX with TLS termination

---

## License

MIT
