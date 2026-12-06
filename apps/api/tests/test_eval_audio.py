from pathlib import Path

import pytest

import evals.score as score


@pytest.fixture
def audio_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    real, tts = tmp_path / "audio", tmp_path / "audio" / "tts"
    tts.mkdir(parents=True)
    monkeypatch.setattr(score, "AUDIO_DIR", real)
    monkeypatch.setattr(score, "TTS_DIR", tts)
    return real, tts


def test_real_recording_wins_over_tts(audio_dirs: tuple[Path, Path]) -> None:
    real, tts = audio_dirs
    (real / "eval-01.ogg").write_bytes(b"human")
    (tts / "eval-01.ogg").write_bytes(b"robot")

    assert score.find_audio({"id": "eval-01"}, mock=False) == (b"human", "audio/ogg", "real")


def test_real_only_never_falls_back_to_tts(audio_dirs: tuple[Path, Path]) -> None:
    _real, tts = audio_dirs
    (tts / "eval-02.ogg").write_bytes(b"robot")

    assert score.find_audio({"id": "eval-02"}, mock=False)[2] == "tts"
    assert score.find_audio({"id": "eval-02"}, mock=False, real_only=True) is None
