"""Speech-to-Text with Groq Whisper."""
import io
import wave
from array import array

import requests

import config


class SpeechError(Exception):
    pass


def check_audio(audio: bytes) -> None:
    """Reject empty or silent recordings (Whisper invents words from silence)."""
    if not audio:
        raise SpeechError("The recording is empty. Please record again.")
    try:
        with wave.open(io.BytesIO(audio)) as w:
            seconds = w.getnframes() / w.getframerate()
            width, frames = w.getsampwidth(), w.readframes(w.getnframes())
    except (wave.Error, EOFError, ZeroDivisionError):
        return  # not a WAV file: let the API decide
    if seconds < 0.4:
        raise SpeechError("That recording was too short. Please speak and then press stop.")
    if width == 2 and frames:
        samples = array("h", frames[: len(frames) // 2 * 2])
        if max(map(abs, samples)) < 300:
            raise SpeechError("I could not hear anything. Check your microphone and record again.")


def transcribe(audio: bytes, language: str) -> str:
    check_audio(audio)
    if not config.groq_api_key():
        raise SpeechError("GROQ_API_KEY is missing. Add it to the .env file and restart the app.")
    try:
        res = requests.post(
            f"{config.groq_base_url()}/audio/transcriptions",
            headers={"Authorization": f"Bearer {config.groq_api_key()}"},
            files={"file": ("speech.wav", audio, "audio/wav")},
            data={"model": config.stt_model(), "language": language, "temperature": "0"},
            timeout=60,
        )
    except requests.RequestException:
        raise SpeechError("Could not reach Groq. Check your internet.") from None
    if res.status_code == 429:
        raise SpeechError("Speech limit reached. Wait a minute, or type your message.")
    if not res.ok:
        raise SpeechError(f"Speech recognition failed (error {res.status_code}).")
    text = str(res.json().get("text", "")).strip()
    if not text:
        raise SpeechError("I did not catch that. Please record again.")
    return text[:1000]
