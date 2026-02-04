#!/bin/bash

echo -e "\033[0;34m=== Backend Setup (Strict Python 3.11 Mode) ===\033[0m"

# 1. Force find Python 3.11
if command -v python3.11 &>/dev/null; then
    PYTHON_CMD=python3.11
    echo -e "\033[0;32m✔ Found Python 3.11 binary\033[0m"
else
    echo -e "\033[0;31m✘ CRITICAL ERROR: Python 3.11 not found.\033[0m"
    echo -e "  Your system is likely using Python 3.12+, which breaks ChromaDB."
    echo -e "  Run this to fix: \033[1;33msudo pacman -S python3.11\033[0m"
    exit 1
fi

# 2. Create fresh Virtual Environment
echo -e "\033[0;34mCreating virtual environment with $PYTHON_CMD...\033[0m"
$PYTHON_CMD -m venv venv

# 3. Activate
source venv/bin/activate

# 4. Upgrade pip tools (Fixes some wheel build issues)
pip install --upgrade pip setuptools wheel

# 5. Generate Dependencies
cat > requirements.txt <<EOL
fastapi==0.109.2
uvicorn[standard]==0.27.1
pydantic==2.6.1
python-multipart==0.0.9
sqlalchemy==2.0.27
alembic==1.13.1
psycopg2-binary==2.9.9
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
langchain==0.1.9
langchain-community==0.0.24
langchain-google-genai==0.0.9
chromadb==0.4.22
faster-whisper==0.10.0
edge-tts==6.1.10
ffmpeg-python==0.2.0
EOL

# 6. Install PyTorch (Ask for GPU)
read -p "Do you have an NVIDIA GPU (RTX 5060)? [y/N] " gpu_choice
if [[ $gpu_choice == [yY] ]]; then
    pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu121
else
    pip install torch torchvision torchaudio
fi

# 7. Install Requirements
echo -e "\033[0;34mInstalling libraries...\033[0m"
pip install -r requirements.txt

echo -e "\033[0;32m=== Setup Complete! ===\033[0m"
echo -e "Run: \033[1;33msource venv/bin/activate\033[0m"