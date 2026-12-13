# Voice Gender Repeater

A FastAPI + Web Audio / Web Speech web application that captures spoken phrases, waits 5 seconds with a live countdown, and repeats the phrase using Microsoft Edge neural voices (`edge-tts`) with selectable gender and accent.

## Features

- **Microphone Capture:** Browser Web Speech API transcription with real-time audio pulse feedback and automatic Web Audio WAV upload fallback (`POST /transcribe`).
- **6 Neural Voices:**
  - `en-IN-NeerjaNeural` — Female (Indian English)
  - `en-IN-PrabhatNeural` — Male (Indian English)
  - `hi-IN-SwaraNeural` — Female (Hindi)
  - `hi-IN-MadhurNeural` — Male (Hindi)
  - `en-US-JennyNeural` — Female (US English)
  - `en-US-GuyNeural` — Male (US English)
- **5-Second Countdown & Playback:** Displays `You said: ...`, ticks down `5s... 4s... 3s... 2s... 1s...`, then synthesizes and plays MP3 audio via `POST /synthesize`.
- **Auto-Loop Mode:** Automatically resumes listening after playback finishes.

## Local Setup

```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `HOST` | `0.0.0.0` | Bind host when running `python main.py` |
| `PORT` | `8000` | Server port (used by PaaS platforms & Docker) |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `CORS_ORIGINS` | `""` | Comma-separated allowed origins (leave empty for same-origin only) |
| `MAX_AUDIO_UPLOAD_BYTES` | `10485760` | Maximum `/transcribe` WAV upload size in bytes (10 MB) |

## Production Deployment

> **Note:** Browsers require **HTTPS** (or `localhost`) for microphone access (`getUserMedia` and Web Speech API). Deploy behind TLS (Render, Railway, Fly.io, Cloud Run, or a reverse proxy like Nginx/Caddy).

### Docker

```bash
docker build -t voice-gender-repeater .
docker run -p 8000:8000 voice-gender-repeater
```

### PaaS (Render / Railway / Heroku)

- Build command: `pip install -r requirements.txt`
- Start command (also defined in `Procfile`): `uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}`
- Health check path: `/health`

## Pushing to GitHub

Once `git` (and optionally `gh`) is installed and signed in:

```bash
git init
git add .
git commit -m "Initial production-ready Voice Gender Repeater"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```
