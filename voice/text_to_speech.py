"""Text-to-Speech with Edge TTS (free, needs internet)."""
import asyncio
import logging

import edge_tts

log = logging.getLogger(__name__)


async def _stream(text: str, voice: str) -> bytes:
    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
    return bytes(audio)


def synthesize(text: str, voice: str) -> bytes | None:
    """Return MP3 bytes, or None if speech could not be made."""
    try:
        return asyncio.run(asyncio.wait_for(_stream(text, voice), timeout=45)) or None
    except Exception as error:  # voice is optional: the text reply still shows
        log.warning("TTS failed: %s", type(error).__name__)
        return None
