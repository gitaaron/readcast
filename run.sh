#!/usr/bin/env bash
set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== ReadCast ==="
echo ""

if [ ! -d "$PROJECT_DIR/venv" ]; then
    echo "ERROR: Virtual environment not found. Run ./install.sh first."
    exit 1
fi

. "$PROJECT_DIR/venv/bin/activate"

if [ ! -f "$PROJECT_DIR/.env" ]; then
    echo "WARNING: .env file not found. The app may fail if API keys are required."
    echo "         Run ./install.sh for guidance on what keys to add."
    echo ""
fi

echo "Starting ReadCast at http://localhost:5023"
echo "Press Ctrl+C to stop."
echo ""

cd "$PROJECT_DIR"
python3 app.py
