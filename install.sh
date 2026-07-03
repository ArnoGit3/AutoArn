#!/usr/bin/env bash
#
# install.sh -- Linux installation script for ARNTECH AUTOMATION TOOLS
#
# Usage:
#   chmod +x install.sh
#   ./install.sh
#
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${APP_DIR}/.venv"

echo "=============================================="
echo " ARNTECH AUTOMATION TOOLS -- Linux Installer"
echo "=============================================="

# 1. Check Python version
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 is not installed. Please install Python 3.12+ first."
    exit 1
fi

PY_VERSION=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
echo "Detected Python version: ${PY_VERSION}"

# 2. Install system dependencies (Tesseract OCR) if apt is available
if command -v apt-get &>/dev/null; then
    echo "Installing system dependencies (tesseract-ocr) -- may prompt for sudo password..."
    sudo apt-get update -qq
    sudo apt-get install -y tesseract-ocr
else
    echo "NOTE: apt-get not found. Please ensure 'tesseract-ocr' is installed manually for OCR features to work."
fi

# 3. Create virtual environment
echo "Creating virtual environment at ${VENV_DIR}..."
python3 -m venv "${VENV_DIR}"
source "${VENV_DIR}/bin/activate"

# 4. Install Python dependencies
echo "Installing Python dependencies..."
pip install --upgrade pip -q
pip install -r "${APP_DIR}/requirements.txt" -q

# 5. Prepare runtime directories
mkdir -p "${APP_DIR}/logs" "${APP_DIR}/backups" "${APP_DIR}/vault/storage" "${APP_DIR}/output"

echo ""
echo "=============================================="
echo " Installation complete."
echo ""
echo " To run the application:"
echo "   source ${VENV_DIR}/bin/activate"
echo "   python3 ${APP_DIR}/main.py"
echo "=============================================="
