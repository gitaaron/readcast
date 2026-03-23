#!/usr/bin/env bash
set -e

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== ReadCast Installer ==="
echo ""

# 1. Check Python 3.9+
echo "[1/4] Checking Python version..."
if ! command -v python3 &>/dev/null; then
    echo "ERROR: python3 not found. Please install Python 3.9 or later."
    exit 1
fi
PYTHON_OK=$(python3 -c "import sys; print('ok' if sys.version_info >= (3, 9) else 'fail')")
if [ "$PYTHON_OK" != "ok" ]; then
    echo "ERROR: Python 3.9+ required. Found: $(python3 -c "import sys; print('.'.join(map(str, sys.version_info[:3])))")"
    exit 1
fi
echo "  Found Python $(python3 -c "import sys; print('.'.join(map(str, sys.version_info[:3])))") — OK"
echo ""

# 2. Create venv
echo "[2/4] Setting up virtual environment..."
VENV_PIP="$PROJECT_DIR/venv/bin/pip"
VENV_OK=false
if [ -d "$PROJECT_DIR/venv" ] && [ -f "$VENV_PIP" ]; then
    # Check that pip's shebang points inside this project dir
    SHEBANG=$(head -1 "$VENV_PIP" 2>/dev/null || true)
    if echo "$SHEBANG" | grep -q "$PROJECT_DIR"; then
        VENV_OK=true
    fi
fi

if $VENV_OK; then
    echo "  Virtual environment already exists at ./venv — skipping creation."
else
    if [ -d "$PROJECT_DIR/venv" ]; then
        echo "  Existing venv has a stale interpreter path — recreating..."
        rm -rf "$PROJECT_DIR/venv"
    fi
    python3 -m venv "$PROJECT_DIR/venv"
    echo "  Created ./venv"
fi
. "$PROJECT_DIR/venv/bin/activate"
echo "  Activated ./venv"
echo ""

# 3. Read TTS engine from config.ini
echo "[3/4] Reading TTS engine from config.ini..."
if [ ! -f "$PROJECT_DIR/config.ini" ]; then
    echo "ERROR: config.ini not found."
    exit 1
fi
TTS_ENGINE=$(python3 -c "
import configparser, sys
cfg = configparser.ConfigParser()
cfg.read('$PROJECT_DIR/config.ini')
engine = cfg.get('tts', 'engine', fallback='').strip()
if not engine:
    print('ERROR: [tts] engine not set in config.ini', file=sys.stderr)
    sys.exit(1)
print(engine)
")
echo "  TTS engine: $TTS_ENGINE"
echo ""

# 4. Install dependencies
echo "[4/4] Installing dependencies..."
pip install --upgrade pip -q
echo "  Installing core dependencies..."
pip install -r "$PROJECT_DIR/requirements-base.txt"

case "$TTS_ENGINE" in
    gtts)
        echo "  Installing gTTS..."
        pip install "gtts>=2.4"
        ;;
    qwen3_api)
        echo "  Installing DashScope (Qwen3 API)..."
        pip install "dashscope>=1.24.6"
        ;;
    qwen3_local)
        echo "  Installing PyTorch, qwen-tts, soundfile (may take several minutes)..."
        pip install torch qwen-tts soundfile
        ;;
    *)
        echo "ERROR: Unknown TTS engine '$TTS_ENGINE' in config.ini."
        echo "       Valid options: gtts, qwen3_api, qwen3_local"
        exit 1
        ;;
esac

echo ""
echo "=== Installation complete ==="
echo ""

# .env guidance
if [ ! -f "$PROJECT_DIR/.env" ]; then
    echo "NEXT STEP: Create a .env file in the project root."
    echo ""
    echo "  Required for all engines:"
    echo "    ANTHROPIC_API_KEY=sk-ant-..."
    case "$TTS_ENGINE" in
        qwen3_api)
            echo ""
            echo "  Also required for engine '$TTS_ENGINE':"
            echo "    DASHSCOPE_API_KEY=sk-..."
            echo "  Get a key at: https://modelstudio.console.alibabacloud.com/?tab=playground#/api-key"
            ;;
        qwen3_local)
            echo ""
            echo "  No extra keys needed for '$TTS_ENGINE'."
            echo "  Model weights download from Hugging Face on first run."
            ;;
    esac
    echo ""
    echo "Then run:  ./run.sh"
else
    echo "  .env already exists."
    echo ""
    echo "To start the app, run:  ./run.sh"
fi
