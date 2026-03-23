import os
import json
import uuid
import time
import hashlib
import requests
import configparser
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from flask import Flask, render_template, request, jsonify, send_from_directory, send_file
from bs4 import BeautifulSoup
import anthropic
import re
import zipfile
import io

# Load config
config = configparser.ConfigParser()
config.read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini"))
TTS_ENGINE = config.get("tts", "engine", fallback="gtts")

app = Flask(__name__)

AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio_files")
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "articles.json")
os.makedirs(AUDIO_DIR, exist_ok=True)


def load_articles():
    if os.path.exists(DB_FILE):
        with open(DB_FILE, "r") as f:
            return json.load(f)
    return []


def save_articles(articles):
    with open(DB_FILE, "w") as f:
        json.dump(articles, f, indent=2)


def fetch_page_content(url):
    """Fetch raw HTML from a URL."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.text


def extract_text_with_bs4(html):
    """Basic extraction using BeautifulSoup as fallback."""
    soup = BeautifulSoup(html, "html.parser")

    # Remove unwanted elements
    for tag in soup.find_all(["script", "style", "nav", "footer", "header", "aside", "iframe", "form"]):
        tag.decompose()

    # Try to get title
    title = ""
    title_tag = soup.find("h1")
    if title_tag:
        title = title_tag.get_text(strip=True)
    elif soup.find("title"):
        title = soup.find("title").get_text(strip=True)

    # Try to find main content area
    main = soup.find("main") or soup.find("article") or soup.find("div", class_=re.compile(r"(content|article|post|entry|blog)"))
    if main:
        paragraphs = main.find_all("p")
    else:
        paragraphs = soup.find_all("p")

    body = "\n\n".join(p.get_text(strip=True) for p in paragraphs if len(p.get_text(strip=True)) > 30)
    return title, body


def extract_with_claude(html, url):
    """Use Claude API to extract article title and body text."""
    try:
        client = anthropic.Anthropic()

        # Trim HTML to avoid token limits
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup.find_all(["script", "style", "iframe", "svg", "img"]):
            tag.decompose()
        text_content = soup.get_text(separator="\n")
        # Limit to ~15k chars
        if len(text_content) > 15000:
            text_content = text_content[:15000]

        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4000,
            messages=[
                {
                    "role": "user",
                    "content": f"""Extract the main article content from this webpage text. The URL is: {url}

Return ONLY a JSON object with two fields:
- "title": the article title (string)
- "body": the full article body text, cleaned up and readable (string). Include all meaningful paragraphs. Do not include navigation, ads, sidebars, author bios, or unrelated content. Keep the article's structure with paragraph breaks (use \\n\\n between paragraphs).

Webpage text:
---
{text_content}
---

Return ONLY valid JSON, nothing else.""",
                }
            ],
        )

        response_text = message.content[0].text.strip()
        # Try to parse JSON from response
        if response_text.startswith("```"):
            response_text = re.sub(r"^```(?:json)?\s*", "", response_text)
            response_text = re.sub(r"\s*```$", "", response_text)

        data = json.loads(response_text)
        return data.get("title", ""), data.get("body", "")
    except Exception as e:
        print(f"Claude extraction failed: {e}")
        return None, None


def _audio_ext():
    """Return the file extension used by the configured TTS engine."""
    return "mp3" if TTS_ENGINE == "gtts" else "wav"


def _generate_gtts(text, filepath):
    from gtts import gTTS
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(filepath)


def _generate_qwen3_api(text, filepath):
    import dashscope
    from urllib.request import urlopen

    voice = config.get("qwen3_api", "voice", fallback="Cherry")
    model = config.get("qwen3_api", "model", fallback="qwen3-tts-flash")
    language = config.get("qwen3_api", "language", fallback="English")

    dashscope.base_http_api_url = "https://dashscope-intl.aliyuncs.com/api/v1"
    response = dashscope.audio.qwen_tts.SpeechSynthesizer.call(
        model=model,
        api_key=os.getenv("DASHSCOPE_API_KEY"),
        text=text,
        voice=voice,
        stream=False,
        format="wav",
    )

    print(f"Qwen3-TTS response status: {response.status_code}")
    print(f"Qwen3-TTS response output: {response.output}")

    if response.status_code != 200:
        raise RuntimeError(f"Qwen3-TTS API error {response.status_code}: {getattr(response, 'message', response)}")

    audio_url = response.output.audio.url
    if not audio_url:
        raise RuntimeError(f"Qwen3-TTS returned no audio URL. Full output: {response.output}")

    with urlopen(audio_url) as audio_response:
        with open(filepath, "wb") as f:
            f.write(audio_response.read())


def _generate_qwen3_local(text, filepath):
    import torch
    import soundfile as sf
    from qwen_tts import Qwen3TTSModel

    model_path = config.get("qwen3_local", "model_path", fallback="Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice")
    voice = config.get("qwen3_local", "voice", fallback="Ryan")

    # Pick the best available device
    if torch.cuda.is_available():
        device = "cuda:0"
        dtype = torch.bfloat16
    elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        device = "mps"
        dtype = torch.float32
    else:
        device = "cpu"
        dtype = torch.float32

    model = Qwen3TTSModel.from_pretrained(model_path, device_map=device, dtype=dtype)
    wavs, sr = model.generate_custom_voice(text=text, language="English", speaker=voice)
    sf.write(filepath, wavs[0], sr)


def generate_audio(text, article_id):
    """Generate audio from text using the engine set in config.ini."""
    ext = _audio_ext()
    filepath = os.path.join(AUDIO_DIR, f"{article_id}.{ext}")
    if os.path.exists(filepath):
        return filepath

    if TTS_ENGINE == "gtts":
        _generate_gtts(text, filepath)
    elif TTS_ENGINE == "qwen3_api":
        _generate_qwen3_api(text, filepath)
    elif TTS_ENGINE == "qwen3_local":
        _generate_qwen3_local(text, filepath)
    else:
        raise ValueError(f"Unknown TTS engine '{TTS_ENGINE}'. Valid options: gtts, qwen3_api, qwen3_local")

    return filepath


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/articles", methods=["GET"])
def get_articles():
    articles = load_articles()
    sorted_articles = sorted(articles, key=lambda a: a.get('added_at', ''), reverse=True)
    return jsonify(sorted_articles)


@app.route("/api/articles", methods=["POST"])
def add_article():
    data = request.json
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL is required"}), 400

    # Check for duplicate
    articles = load_articles()
    for a in articles:
        if a["url"] == url:
            return jsonify({"error": "Article already added"}), 409

    article_id = str(uuid.uuid4())[:8]

    try:
        # Fetch page
        html = fetch_page_content(url)

        # Try Claude first, fall back to BS4
        title, body = extract_with_claude(html, url)
        if not body:
            title, body = extract_text_with_bs4(html)

        if not body or len(body) < 50:
            return jsonify({"error": "Could not extract meaningful content from this URL"}), 422

        if not title:
            title = "Untitled Article"

        # Generate audio
        full_text = f"{title}. \n\n {body}"
        audio_path = generate_audio(full_text, article_id)

        # Get audio duration estimate (~150 words per minute)
        word_count = len(full_text.split())
        duration_seconds = int((word_count / 150) * 60)

        article = {
            "id": article_id,
            "title": title,
            "url": url,
            "body_preview": body[:200] + "..." if len(body) > 200 else body,
            "word_count": word_count,
            "duration_seconds": duration_seconds,
            "audio_file": f"{article_id}.{_audio_ext()}",
            "added_at": datetime.now().isoformat(),
            "status": "ready",
        }

        articles.append(article)
        save_articles(articles)
        return jsonify(article), 201

    except requests.exceptions.RequestException as e:
        return jsonify({"error": f"Failed to fetch URL: {str(e)}"}), 422
    except Exception as e:
        return jsonify({"error": f"Processing failed: {str(e)}"}), 500


@app.route("/api/articles/<article_id>", methods=["DELETE"])
def delete_article(article_id):
    articles = load_articles()
    articles = [a for a in articles if a["id"] != article_id]
    save_articles(articles)

    # Remove audio file
    audio_path = os.path.join(AUDIO_DIR, f"{article_id}.{_audio_ext()}")
    if os.path.exists(audio_path):
        os.remove(audio_path)

    return jsonify({"success": True})


@app.route("/audio/<filename>")
def serve_audio(filename):
    return send_from_directory(AUDIO_DIR, filename)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5023)
