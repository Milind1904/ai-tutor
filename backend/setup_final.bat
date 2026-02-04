@echo off
echo ===============================================
echo       AI Tutor Backend Setup (Windows)
echo ===============================================

:: 1. Create Environment with Python 3.11
echo [Step 1/5] Creating 'ai-backend' environment...
call conda create -n ai-backend python=3.11 -y

:: 2. Install Binary Dependencies via Conda
:: We intentionally skip faster-whisper here to avoid conflicts
echo [Step 2/5] Installing binaries (AV, FFmpeg, Postgres)...
call conda install -n ai-backend -c conda-forge av ffmpeg psycopg2 sqlalchemy pydantic -y

:: 3. Install AI Model via Pip
:: Installing this via pip AFTER Conda installs 'av' prevents compilation errors
echo [Step 3/5] Installing faster-whisper...
call conda run -n ai-backend pip install faster-whisper

:: 4. Install PyTorch (CUDA 12.1)
:: Standard PyTorch for Windows with NVIDIA support
echo [Step 4/5] Installing PyTorch (CUDA 12.1)...
call conda run -n ai-backend pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

:: 5. Install Remaining Libraries
echo [Step 5/5] Installing remaining libraries...
call conda run -n ai-backend pip install fastapi==0.109.2 uvicorn[standard]==0.27.1 python-multipart==0.0.9 alembic==1.13.1 python-jose[cryptography]==3.3.0 passlib[bcrypt]==1.7.4 langchain==0.1.9 langchain-community==0.0.24 langchain-google-genai==0.0.9 chromadb==0.4.22 edge-tts==6.1.10 ffmpeg-python==0.2.0

echo ===============================================
echo             Setup Complete!
echo ===============================================
echo To start working, run:
echo    conda activate ai-backend
pause