import os
import json
import uuid
import time
import hashlib
import requests
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_from_directory, send_file
from bs4 import BeautifulSoup
from gtts import gTTS
import anthropic
import re
import zipfile
import io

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


def generate_audio(text, article_id):
    """Generate MP3 audio from text using gTTS."""
    filepath = os.path.join(AUDIO_DIR, f"{article_id}.mp3")
    if os.path.exists(filepath):
        return filepath

    # Split long text into chunks for gTTS (it has limits)
    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(filepath)
    return filepath


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/articles", methods=["GET"])
def get_articles():
    articles = load_articles()
    return jsonify(articles)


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

        # Get audio duration estimate (~150 words per minute for gTTS)
        word_count = len(full_text.split())
        duration_seconds = int((word_count / 150) * 60)

        article = {
            "id": article_id,
            "title": title,
            "url": url,
            "body_preview": body[:200] + "..." if len(body) > 200 else body,
            "word_count": word_count,
            "duration_seconds": duration_seconds,
            "audio_file": f"{article_id}.mp3",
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
    audio_path = os.path.join(AUDIO_DIR, f"{article_id}.mp3")
    if os.path.exists(audio_path):
        os.remove(audio_path)

    return jsonify({"success": True})


@app.route("/audio/<filename>")
def serve_audio(filename):
    return send_from_directory(AUDIO_DIR, filename)


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5023)
