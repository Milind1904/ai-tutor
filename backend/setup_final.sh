#!/bin/bash

# ANSI Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}=== AI Tutor Backend Setup (Final Fix) ===${NC}"

# 1. Initialize Conda Hook
eval "$(conda shell.bash hook)"

# 2. Create Environment with Python 3.11 (STRICT)
echo -e "${BLUE}Creating 'ai-backend' with Python 3.11...${NC}"
conda create -n ai-backend python=3.11 -y

# 3. Install Binary-Heavy Packages via Conda
# We install these here to avoid compiling them with GCC
echo -e "${BLUE}Installing binary dependencies (FFmpeg, AV, Postgres)...${NC}"
conda install -n ai-backend -c conda-forge -y \
    av \
    ffmpeg \
    faster-whisper \
    psycopg2 \
    sqlalchemy \
    pydantic

# 4. Install PyTorch (Universal CUDA 12.1)
echo -e "${BLUE}Installing PyTorch (CUDA 12.1)...${NC}"
conda run -n ai-backend pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121

# 5. Install Remaining Pure Python Libs via Pip
echo -e "${BLUE}Installing remaining libraries...${NC}"
conda run -n ai-backend pip install \
    fastapi==0.109.2 \
    uvicorn[standard]==0.27.1 \
    python-multipart==0.0.9 \
    alembic==1.13.1 \
    python-jose[cryptography]==3.3.0 \
    passlib[bcrypt]==1.7.4 \
    langchain==0.1.9 \
    langchain-community==0.0.24 \
    langchain-google-genai==0.0.9 \
    chromadb==0.4.22 \
    edge-tts==6.1.10 \
    ffmpeg-python==0.2.0

echo -e "${GREEN}=== Setup Complete! ===${NC}"
echo -e "Now run this command manually:"
echo -e "  ${YELLOW}conda activate ai-backend${NC}"