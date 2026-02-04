#!/bin/bash

# ANSI Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo -e "${BLUE}=== AI Tutor Backend Setup (Conda Binary Fix) ===${NC}"

# 1. Initialize Conda
eval "$(conda shell.bash hook)"

# 2. Create Environment with BINARY dependencies
# We move faster-whisper to Conda to prevent Pip from compiling 'av'
echo -e "${BLUE}Creating Conda environment 'ai-backend' with pre-compiled binaries...${NC}"
conda create -n ai-backend python=3.11 \
    av ffmpeg faster-whisper \
    -c conda-forge -y

# 3. Activate
echo -e "${BLUE}Activating environment...${NC}"
conda activate ai-backend

# 4. Generate pip requirements
# EXCLUDING: faster-whisper, av, ffmpeg-python (handled by Conda now)
echo -e "${BLUE}Generating requirements.txt...${NC}"
cat > requirements.txt <<EOL
# --- Core API ---
fastapi==0.109.2
uvicorn[standard]==0.27.1
pydantic==2.6.1
python-multipart==0.0.9

# --- Database ---
sqlalchemy==2.0.27
alembic==1.13.1
psycopg2-binary==2.9.9

# --- Security ---
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4

# --- AI & Vector DB ---
langchain==0.1.9
langchain-community==0.0.24
langchain-google-genai==0.0.9
chromadb==0.4.22

# --- Audio Utils ---
edge-tts==6.1.10
ffmpeg-python==0.2.0
EOL

# 5. GPU Support
echo -e "${YELLOW}--------------------------------------------------${NC}"
read -p "Install NVIDIA CUDA support (RTX Cards)? [y/N] " gpu_choice

if [[ $gpu_choice == [yY] ]]; then
    # Force reinstall PyTorch via Pip for specific CUDA 12.1 support
    # (Conda's pytorch can sometimes be huge or mismatch versions)
    pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
else
    pip install torch torchvision torchaudio
fi

# 6. Install remaining pure-python libs
echo -e "${BLUE}Installing Pip libraries...${NC}"
pip install -r requirements.txt

echo -e "${GREEN}=== Setup Complete! ===${NC}"
echo -e "To start working, run:"
echo -e "  ${YELLOW}conda activate ai-backend${NC}"