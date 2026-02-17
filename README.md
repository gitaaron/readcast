# ReadCast 🎧

A mobile-friendly web app that converts articles into podcast-style audio. Paste any article URL, and ReadCast extracts the text and generates an MP3 you can listen to with full playback controls.

## Features

- **Article Extraction** — Uses Claude (Sonnet) API to intelligently extract article titles and body text from any URL, with BeautifulSoup fallback
- **Text-to-Speech** — Converts extracted text to MP3 audio using Google TTS
- **Podcast-Style Player** — Play/pause, skip ±10s, previous/next article, progress bar with seek
- **Mobile-First UI** — Designed for phones with safe-area support, smooth animations, and touch-friendly controls
- **Article Library** — All your articles in one list, easy to manage

## Quick Start

### 1. Prerequisites

- **Python 3.9+**
- **Anthropic API key** — set as environment variable

### 2. Install

```bash
cd readcast
pip install -r requirements.txt
```

### 3. Set your API key

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
```

### 4. Run

```bash
python app.py
```

Open **http://localhost:5000** on your phone or browser.

## How It Works

1. You paste an article URL and tap "Add & Convert to Audio"
2. The backend fetches the page HTML
3. Claude Sonnet extracts the title and body text (falls back to BeautifulSoup if the API is unavailable)
4. Google TTS converts the text to an MP3 file stored in `audio_files/`
5. The article appears in your library, ready to play

## Project Structure

```
readcast/
├── app.py              # Flask backend (API + routes)
├── requirements.txt    # Python dependencies
├── articles.json       # Article metadata (auto-created)
├── audio_files/        # Generated MP3s (auto-created)
├── templates/
│   └── index.html      # Full frontend (HTML + CSS + JS)
└── README.md
```

## Notes

- Audio files are stored locally in the `audio_files/` directory
- Article metadata is stored in `articles.json`
- The app runs on port 5000 by default
- For production use, consider running behind gunicorn/nginx
