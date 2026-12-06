"""Generate synthetic voice notes for evals (macOS only: uses `say` and ffmpeg).

Writes evals/audio/tts/<case-id>.ogg as 16 kHz mono Opus, matching WhatsApp voice notes.
These are labelled "tts" in RESULTS.md and are a stand-in until real recordings exist in
evals/audio/<case-id>.ogg (real files always take precedence). An English TTS voice reading
Shona/Ndebele is a poor proxy for a real speaker, so treat audio numbers on tts input as a
pipeline smoke test, not a quality claim.

    uv run python -m evals.make_tts_audio
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from evals.score import DATASET_PATH, TTS_DIR

VOICE = "Samantha"


def synthesise(text: str, out_path: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        aiff = Path(tmp) / "voice.aiff"
        subprocess.run(["say", "-v", VOICE, "-o", str(aiff), text], check=True)
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-y", "-i", str(aiff), "-ac", "1", "-ar", "16000"]
            + ["-c:a", "libopus", "-b:a", "24k", str(out_path)],
            check=True,
        )


def main() -> None:
    for tool in ("say", "ffmpeg"):
        if shutil.which(tool) is None:
            sys.exit(f"{tool} not found; this generator needs macOS `say` and ffmpeg")
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    cases = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    for case in cases:
        out = TTS_DIR / f"{case['id']}.ogg"
        synthesise(case["message"], out)
        print(f"{out.name}: {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
