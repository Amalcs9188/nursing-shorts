"""Text-to-speech with word timings, using Microsoft's free Edge voices (edge-tts)."""
import asyncio
import time

import edge_tts


async def _speak(text, voice, rate, out_mp3):
    words = []
    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7          # 100-ns units -> seconds
                end = start + chunk["duration"] / 1e7
                words.append((start, end, chunk["text"]))
    return words


def speak(text, voice, rate, out_mp3):
    """Writes out_mp3 and returns [(start, end, word), ...] relative to the clip start."""
    for attempt in range(5):                       # the free service sometimes drops a connection
        try:
            words = asyncio.run(_speak(text, voice, rate, out_mp3))
            if words:
                return words
        except Exception:
            if attempt == 4:
                raise
        time.sleep(2 + attempt * 3)
    raise RuntimeError("no word timings returned for: " + text)
