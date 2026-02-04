import os
import pathlib

# Define the project name
PROJECT_NAME = "ai-tutor-platform"

# Define the file content for docker-compose.yml
DOCKER_COMPOSE_CONTENT = """version: '3.8'

services:
  db:
    image: postgres:15
    volumes:
      - postgres_data:/var/lib/postgresql/data
    environment:
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
      - POSTGRES_DB=ai_tutor
    ports:
      - "5432:5432"

  backend:
    build: ./backend
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
    volumes:
      - ./backend:/app
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/ai_tutor
    depends_on:
      - db

  frontend:
    build: ./frontend
    volumes:
      - ./frontend:/app
      - /app/node_modules
    ports:
      - "5173:5173"
    depends_on:
      - backend

volumes:
  postgres_data:
"""

# Define the directory structure
structure = {
    PROJECT_NAME: {
        "docker-compose.yml": DOCKER_COMPOSE_CONTENT,
        ".gitignore": "venv/\nnode_modules/\n__pycache__/\n.env\n.DS_Store\n",
        "README.md": "# AI Tutor Platform\n\n## Setup\n1. Run `docker-compose up --build`",
        
        # --- FRONTEND STRUCTURE ---
        "frontend": {
            "public": {},
            "src": {
                "api": {
                    "client.ts": "// Axios setup",
                    "auth.ts": "// Login/Register API calls",
                    "chat.ts": "// Chat API calls"
                },
                "assets": {},
                "components": {
                    "ui": {},     # Reusable buttons/inputs
                    "layout": {}, # Sidebar/Navbar
                    "chat": {},   # ChatBubble/VoiceRecorder
                    "video": {}   # VideoPlayer
                },
                "hooks": {
                    "useAuth.ts": "",
                    "useChat.ts": "",
                    "useAudio.ts": ""
                },
                "pages": {
                    "Login.tsx": "",
                    "Dashboard.tsx": "",
                    "Classroom.tsx": "",
                    "AdminUpload.tsx": ""
                },
                "store": {
                    "useStore.ts": "// Zustand store"
                },
                "App.tsx": "",
                "main.tsx": ""
            },
            ".env": "VITE_API_URL=http://localhost:8000",
            "package.json": "{}" # Placeholder
        },

        # --- BACKEND STRUCTURE ---
        "backend": {
            "app": {
                "__init__.py": "",
                "main.py": "from fastapi import FastAPI\n\napp = FastAPI()\n\n@app.get('/')\ndef read_root():\n    return {'message': 'AI Tutor API is running'}",
                
                "api": {
                    "__init__.py": "",
                    "api.py": "",
                    "v1": {
                        "__init__.py": "",
                        "auth.py": "",
                        "courses.py": "",
                        "chat.py": "",
                        "upload.py": ""
                    }
                },
                "core": {
                    "__init__.py": "",
                    "config.py": "",
                    "security.py": ""
                },
                "db": {
                    "__init__.py": "",
                    "base.py": "",
                    "session.py": "",
                    "models.py": "# Paste the SQLAlchemy code provided earlier here"
                },
                "schemas": {
                    "__init__.py": "",
                    "user.py": "",
                    "course.py": ""
                },
                "services": {
                    "__init__.py": "",
                    "auth_service.py": "",
                    "video_service.py": ""
                },
                
                # --- AI ENGINE (Person 3) ---
                "ai_engine": {
                    "__init__.py": "",
                    "orchestrator.py": "# Main interface for the backend",
                    "chains": {
                        "__init__.py": "",
                        "rag_chain.py": "",
                        "quiz_chain.py": ""
                    },
                    "ingestion": {
                        "__init__.py": "",
                        "audio_loader.py": "",
                        "transcriber.py": "",
                        "embedder.py": ""
                    },
                    "voice": {
                        "__init__.py": "",
                        "stt.py": "",
                        "tts.py": ""
                    },
                    "prompts": {
                        "__init__.py": "",
                        "tutor_prompt.py": "",
                        "quiz_prompt.py": ""
                    }
                }
            },
            "alembic": {},
            "requirements.txt": "fastapi\nuvicorn\nsqlalchemy\npsycopg2-binary\npython-multipart\npython-jose[cryptography]\npasslib[bcrypt]\nlangchain\nchromadb\nopenai\ngoogle-generativeai",
            "Dockerfile": "FROM python:3.9\nWORKDIR /app\nCOPY requirements.txt .\nRUN pip install --no-cache-dir -r requirements.txt\nCOPY . .\nCMD [\"uvicorn\", \"app.main:app\", \"--host\", \"0.0.0.0\", \"--port\", \"8000\"]"
        }
    }
}

def create_structure(base_path, structure):
    for name, content in structure.items():
        path = base_path / name
        
        if isinstance(content, dict):
            # It's a directory
            if not path.exists():
                os.makedirs(path)
                print(f"Created directory: {path}")
            create_structure(path, content)
        else:
            # It's a file
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"Created file: {path}")

if __name__ == "__main__":
    current_path = pathlib.Path.cwd()
    print(f"Generating project structure in: {current_path}")
    create_structure(current_path, structure)
    print("\n✅ Project structure generated successfully!")
    print("\nNext Steps:")
    print("1. cd ai-tutor-platform")
    print("2. (Person 1) cd frontend && npm install")
    print("3. (Person 2) cd backend && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt")
    print("4. Run `docker-compose up --build` to start everything.")