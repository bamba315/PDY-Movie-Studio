"""Dialogue with Kokoro (Apache-2.0 model), run locally on the CPU.

Optional: needs `pip install -e ".[speech]"` and the two model files.
"""

import threading
import wave
from pathlib import Path

from app.core.config import get_settings
from app.services.job_errors import JobError

# The first letter of a voice name is its language. Japanese and Chinese
# voices need an extra phonemiser and are not offered.
LANGUAGES = {"a": "en-us", "b": "en-gb", "e": "es", "f": "fr-fr", "h": "hi", "i": "it", "p": "pt-br"}

_lock = threading.Lock()
_engine = None
_loaded_from = None


def _load():
    global _engine, _loaded_from
    settings = get_settings()
    paths = (settings.kokoro_model_path, settings.kokoro_voices_path)
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise JobError(f"Speech model files are missing: {', '.join(missing)}. See the README.")
    try:
        from kokoro_onnx import Kokoro
    except ImportError as exc:
        raise JobError('Speech is not installed. Run: pip install -e ".[speech]"') from exc
    with _lock:
        if _loaded_from != paths:
            _engine, _loaded_from = Kokoro(str(paths[0]), str(paths[1])), paths
    return _engine


def available_voices() -> list[str]:
    """Voice names, or an empty list when speech is not set up."""
    try:
        return sorted(v for v in _load().get_voices() if v[0] in LANGUAGES)
    except JobError:
        return []


def synthesize(text: str, voice: str, speed: float, destination: Path) -> None:
    engine = _load()
    if voice[:1] not in LANGUAGES or voice not in engine.get_voices():
        raise JobError(f"Unknown voice '{voice}'")
    samples, rate = engine.create(text, voice=voice, speed=speed, lang=LANGUAGES[voice[0]])

    import numpy

    pcm = (numpy.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    with wave.open(str(destination), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(pcm.tobytes())
