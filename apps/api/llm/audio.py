"""In-memory voice note normalisation: any ffmpeg-readable input -> 16 kHz mono 16-bit WAV.

Audio is piped through ffmpeg stdin/stdout and never written to disk.
"""

import asyncio
import io
import logging
import shutil
import wave

logger = logging.getLogger("creditledger.llm.audio")

TARGET_SAMPLE_RATE = 16000
TARGET_CHANNELS = 1
SAMPLE_WIDTH_BYTES = 2
FFMPEG_TIMEOUT_S = 20.0
WAV_MIME = "audio/wav"


class AudioNormalisationError(Exception):
    """ffmpeg is missing, timed out, or could not decode the input."""


def _pcm_to_wav(pcm: bytes) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(TARGET_CHANNELS)
        wav.setsampwidth(SAMPLE_WIDTH_BYTES)
        wav.setframerate(TARGET_SAMPLE_RATE)
        wav.writeframes(pcm)
    return buf.getvalue()


async def to_wav_16k_mono(audio_bytes: bytes) -> bytes:
    """Decode audio_bytes (e.g. WhatsApp OGG/Opus) to 16 kHz mono s16le WAV bytes."""
    if not audio_bytes:
        raise AudioNormalisationError("empty audio payload")
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise AudioNormalisationError("ffmpeg not found on PATH")

    # Raw PCM on stdout; the WAV header is built in Python because ffmpeg cannot
    # seek back to fill in RIFF sizes when writing WAV to a pipe.
    proc = await asyncio.create_subprocess_exec(
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        "pipe:0",
        "-ac",
        str(TARGET_CHANNELS),
        "-ar",
        str(TARGET_SAMPLE_RATE),
        "-f",
        "s16le",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        pcm, err = await asyncio.wait_for(proc.communicate(audio_bytes), FFMPEG_TIMEOUT_S)
    except TimeoutError as exc:
        proc.kill()
        await proc.wait()
        raise AudioNormalisationError(f"ffmpeg timed out after {FFMPEG_TIMEOUT_S}s") from exc

    if proc.returncode != 0:
        raise AudioNormalisationError(
            f"ffmpeg exited {proc.returncode}: {err.decode(errors='replace').strip()[:300]}"
        )
    if not pcm:
        raise AudioNormalisationError("ffmpeg produced no audio samples")
    assert len(pcm) % (SAMPLE_WIDTH_BYTES * TARGET_CHANNELS) == 0, "partial PCM frame"
    return _pcm_to_wav(pcm)


async def normalise_for_model(audio_bytes: bytes, content_type: str) -> tuple[bytes, str]:
    """Return (wav_bytes, "audio/wav"); on failure log and return the original payload."""
    try:
        return await to_wav_16k_mono(audio_bytes), WAV_MIME
    except AudioNormalisationError as exc:
        # Explicit degraded path: models may still accept the original container,
        # and failing the whole voice note during the demo is worse.
        logger.warning("Audio normalisation failed (%s); sending original %s", exc, content_type)
        return audio_bytes, content_type
