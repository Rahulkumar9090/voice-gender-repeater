"""FastAPI backend for the Voice Gender Repeater web application."""

import io
import logging
import os
from pathlib import Path
from typing import Literal

import edge_tts
import speech_recognition as sr
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("voice_gender_repeater")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_AUDIO_UPLOAD_BYTES = int(os.getenv("MAX_AUDIO_UPLOAD_BYTES", str(10 * 1024 * 1024)))

VOICES = [
    {
        "id": "en-IN-NeerjaNeural",
        "label": "Female (Indian English)",
        "gender": "female",
        "accent": "Indian English",
        "language": "en-IN",
    },
    {
        "id": "en-IN-PrabhatNeural",
        "label": "Male (Indian English)",
        "gender": "male",
        "accent": "Indian English",
        "language": "en-IN",
    },
    {
        "id": "hi-IN-SwaraNeural",
        "label": "Female (Hindi)",
        "gender": "female",
        "accent": "Hindi",
        "language": "hi-IN",
    },
    {
        "id": "hi-IN-MadhurNeural",
        "label": "Male (Hindi)",
        "gender": "male",
        "accent": "Hindi",
        "language": "hi-IN",
    },
    {
        "id": "en-US-JennyNeural",
        "label": "Female (US English)",
        "gender": "female",
        "accent": "US English",
        "language": "en-US",
    },
    {
        "id": "en-US-GuyNeural",
        "label": "Male (US English)",
        "gender": "male",
        "accent": "US English",
        "language": "en-US",
    },
]

VOICE_IDS = {voice["id"] for voice in VOICES}

app = FastAPI(title="Voice Gender Repeater", version="1.0.0")

cors_origins_raw = os.getenv("CORS_ORIGINS", "")
cors_origins = [origin.strip() for origin in cors_origins_raw.split(",") if origin.strip()]
if cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Attach standard security headers to all HTTP responses."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class SynthesizeRequest(BaseModel):
    """Request payload for neural text-to-speech synthesis."""

    text: str = Field(..., min_length=1, max_length=2000)
    voice: str = Field(default="en-IN-NeerjaNeural")


def _recognize_wav_bytes(audio_bytes: bytes, language: str) -> dict[str, str | bool]:
    """Run SpeechRecognition on WAV bytes synchronously inside a threadpool."""
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio_data = recognizer.record(source)
    except Exception as exc:
        raise ValueError(f"Invalid audio file: {exc}") from exc

    try:
        transcript = recognizer.recognize_google(audio_data, language=language)
        return {"text": transcript, "recognized": True}
    except sr.UnknownValueError:
        return {"text": "", "recognized": False}
    except sr.RequestError as exc:
        raise RuntimeError(f"Speech recognition service unavailable: {exc}") from exc


@app.get("/")
async def index() -> FileResponse:
    """Serve the single-page frontend."""
    index_path = STATIC_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend not found")
    return FileResponse(index_path)


@app.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/voices")
async def get_voices() -> dict[str, list[dict[str, str]]]:
    """Return available neural voices."""
    return {"voices": VOICES}


@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: Literal["en-IN", "hi-IN", "en-US"] = Form("en-IN"),
) -> dict[str, str | bool]:
    """Transcribe an uploaded WAV audio clip into text."""
    audio_bytes = await file.read(MAX_AUDIO_UPLOAD_BYTES + 1)
    if len(audio_bytes) > MAX_AUDIO_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded audio file exceeds maximum allowed size")
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty")

    try:
        return await run_in_threadpool(_recognize_wav_bytes, audio_bytes, language)
    except ValueError as exc:
        logger.warning("Invalid audio upload for transcription: %s", exc)
        raise HTTPException(status_code=400, detail="Invalid WAV audio file") from exc
    except RuntimeError as exc:
        logger.exception("Speech recognition upstream error")
        raise HTTPException(status_code=502, detail="Speech recognition service unavailable") from exc


@app.post("/synthesize")
async def synthesize_speech(payload: SynthesizeRequest) -> Response:
    """Synthesize text into MP3 audio using the selected edge-tts neural voice."""
    clean_text = payload.text.strip()
    if not clean_text:
        raise HTTPException(status_code=400, detail="Text must not be empty")

    if payload.voice not in VOICE_IDS:
        raise HTTPException(status_code=400, detail=f"Unsupported voice: {payload.voice}")

    try:
        communicate = edge_tts.Communicate(text=clean_text, voice=payload.voice)
        audio_chunks = bytearray()
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                audio_chunks.extend(chunk["data"])
    except Exception as exc:
        logger.exception("TTS synthesis failed for voice=%s", payload.voice)
        raise HTTPException(status_code=502, detail="TTS synthesis service failed") from exc

    if not audio_chunks:
        raise HTTPException(status_code=502, detail="TTS synthesis returned empty audio")

    return Response(
        content=bytes(audio_chunks),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store"},
    )


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=False)
