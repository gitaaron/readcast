# ReadCast 🎧

A mobile-friendly web app that converts articles into podcast-style audio. Paste any article URL, and ReadCast extracts the text and generates audio you can listen to with full playback controls.

## Features

- **Article Extraction** — Uses Claude (Sonnet) API to intelligently extract article titles and body text from any URL, with BeautifulSoup fallback
- **Text-to-Speech** — Configurable TTS engine: Google TTS, Qwen3-TTS via API, or Qwen3-TTS locally
- **Podcast-Style Player** — Play/pause, skip ±10s, previous/next article, progress bar with seek
- **Mobile-First UI** — Designed for phones with safe-area support, smooth animations, and touch-friendly controls
- **Article Library** — All your articles in one list, easy to manage

## Quick Start

### 1. Prerequisites

- **Python 3.9+**
- **Anthropic API key** ([get one here](https://console.anthropic.com/))
- **TTS engine dependency** — see [Choosing a TTS Engine](#choosing-a-tts-engine)

### 2. Choose your TTS engine

Open `config.ini` and set the `engine` value under `[tts]`:

```ini
[tts]
engine = gtts        # Options: gtts | qwen3_api | qwen3_local
```

See [Choosing a TTS Engine](#choosing-a-tts-engine) for details.

### 3. Install

```bash
./install.sh
```

This will:
- Verify Python 3.9+
- Create a virtual environment at `./venv`
- Install only the dependencies required for your chosen TTS engine
- Tell you which API keys to put in `.env`

### 4. Create `.env`

`install.sh` will tell you exactly what's needed. At minimum:

```
ANTHROPIC_API_KEY=sk-ant-...
```

If using `qwen3_api`, also add:

```
DASHSCOPE_API_KEY=sk-...
```

### 5. Run

```bash
./run.sh
```

Open **http://localhost:5023** in your browser or on your phone.

---

## Choosing a TTS Engine

Set `engine` in `config.ini` to one of the following:

### `gtts` — Google Text-to-Speech

Free, no API key required. Lower quality, requires an internet connection.

```ini
[tts]
engine = gtts
```

No additional setup needed.

### `qwen3_api` — Qwen3-TTS via Alibaba Cloud API

High quality, low cost (~$0.04 per 5-minute article). Requires a DashScope API key.

```ini
[tts]
engine = qwen3_api

[qwen3_api]
voice = Cherry
model = qwen3-tts-flash
language = English
```

**Getting a DashScope API key:**
1. Sign up or log in at [Alibaba Cloud Model Studio](https://modelstudio.console.alibabacloud.com/?tab=playground#/api-key)
2. Click **Create API Key**
3. Select your account and default workspace, then confirm
4. Copy the generated key and add it to your `.env` as `DASHSCOPE_API_KEY`

### `qwen3_local` — Qwen3-TTS running locally

Free after setup, no API calls. Requires a GPU and additional dependencies.

```ini
[tts]
engine = qwen3_local

[qwen3_local]
model_path = Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice
```

Install the extra dependencies:

```bash
pip install torch qwen-tts soundfile
```

Model weights will be downloaded automatically from Hugging Face on first run.

Available English voices: `Ryan`, `Aiden`

---

## How It Works

1. You paste an article URL and tap "Add & Convert to Audio"
2. The backend fetches the page HTML
3. Claude Sonnet extracts the title and body text (falls back to BeautifulSoup if the API is unavailable)
4. The configured TTS engine converts the text to an audio file stored in `audio_files/`
5. The article appears in your library, ready to play

## Project Structure

```
readcast/
├── app.py              # Flask backend (API + routes)
├── config.ini          # TTS engine configuration
├── requirements-base.txt  # Core Python dependencies (TTS deps installed by install.sh)
├── .env                # API keys (create this yourself)
├── articles.json       # Article metadata (auto-created)
├── audio_files/        # Generated audio files (auto-created)
├── templates/
│   └── index.html      # Full frontend (HTML + CSS + JS)
└── README.md
```

## Notes

- Audio files are stored locally in the `audio_files/` directory
- Article metadata is stored in `articles.json`
- The app runs on port 5023 by default
- For production use, consider running behind gunicorn/nginx
