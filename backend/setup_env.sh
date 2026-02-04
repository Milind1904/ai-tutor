#!/bin/bash

# ANSI Colors for nicer output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${BLUE}=== AI Tutor Platform Backend Setup ===${NC}"

# 1. Check for Python 3.11
if command -v python3.11 &>/dev/null; then
    PYTHON_CMD=python3.11
    echo -e "${GREEN}✔ Found Python 3.11${NC}"
else
    echo -e "${YELLOW}⚠ Python 3.11 not found. Checking for 'python3'...${NC}"
    if command -v python3 &>/dev/null; then
        PY_VER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
        if [[ "$PY_VER" == "3.11" ]]; then
            PYTHON_CMD=python3
            echo -e "${GREEN}✔ Found Python 3.11 via 'python3' command${NC}"
        else
            echo -e "${RED}✘ Error: Found Python $PY_VER. This stack is optimized for Python 3.11.${NC}"
            echo -e "  Please install python 3.11 (e.g., 'sudo pacman -S python311')"
            read -p "  Continue anyway? (May break dependencies) [y/N] " confirm
            if [[ $confirm != [yY] ]]; then exit 1; fi
            PYTHON_CMD=python3
        fi
    else
        echo -e "${RED}✘ Python is not installed.${NC}"
        exit 1
    fi
fi

# 2. Create Virtual Environment
if [ -d "venv" ]; then
    echo -e "${YELLOW}venv already exists. Skipping creation.${NC}"
else
    echo -e "${BLUE}Creating virtual environment...${NC}"
    $PYTHON_CMD -m venv venv
    echo -e "${GREEN}✔ venv created${NC}"
fi

# 3. Activate Virtual Environment
source venv/bin/activate

# 4. Upgrade pip immediately
echo -e "${BLUE}Upgrading pip...${NC}"
pip install --upgrade pip

# 5. Generate requirements.txt with LOCKED versions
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

# --- Audio Processing ---
faster-whisper==0.10.0
edge-tts==6.1.10
ffmpeg-python==0.2.0
EOL
echo -e "${GREEN}✔ requirements.txt generated${NC}"

# 6. Handle PyTorch (GPU vs CPU)
echo -e "${YELLOW}--------------------------------------------------${NC}"
echo -e "Hardware Check: Do you have an NVIDIA GPU?"
echo -e " - Select 'y' for your RTX 5060 (installs CUDA support)"
echo -e " - Select 'n' for generic laptops (installs CPU only)"
read -p "Install NVIDIA CUDA support? [y/N] " gpu_choice

if [[ $gpu_choice == [yY] ]]; then
    echo -e "${BLUE}Installing PyTorch with CUDA 12.1 support...${NC}"
    # Install PyTorch first to prevent pip from overwriting it with the CPU version later
    pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
else
    echo -e "${BLUE}Installing Standard PyTorch (CPU)...${NC}"
    pip install torch torchvision torchaudio
fi

# 7. Install the rest of the requirements
echo -e "${BLUE}Installing remaining dependencies from requirements.txt...${NC}"
pip install -r requirements.txt

# 8. Final Check for FFmpeg
if command -v ffmpeg &>/dev/null; then
    echo -e "${GREEN}✔ FFmpeg found in system path${NC}"
else
    echo -e "${RED}✘ FFmpeg not found!${NC}"
    echo -e "  You must install it for audio processing to work."
    echo -e "  Run: sudo pacman -S ffmpeg"
fi

echo -e "${GREEN}=== Setup Complete! ===${NC}"
echo -e "To start working, run:"
echo -e "  ${YELLOW}source venv/bin/activate${NC}"