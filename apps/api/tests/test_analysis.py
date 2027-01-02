import numpy
from scipy.io import wavfile

from app.services.analysis import analyze_beats, analyze_quality


def test_quality_analyzes_synthetic_video(tmp_path):
    import cv2

    path = tmp_path / "sample.avi"
    writer = cv2.VideoWriter(
        str(path),
        cv2.VideoWriter_fourcc(*"MJPG"),
        24,
        (320, 240),
    )
    assert writer.isOpened()
    for index in range(90):
        frame = numpy.full((240, 320, 3), 80 if index % 2 else 100, dtype=numpy.uint8)
        writer.write(frame)
    writer.release()
    result = analyze_quality(path)
    assert result["frames"] == 90
    assert result["checked_frames"] == 3
    assert result["quality_score"] >= 0
    assert result["status"] in {"pass", "review"}


def test_beats_analyzes_synthetic_audio(tmp_path):
    sample_rate = 44100
    seconds = 4
    samples = numpy.zeros(sample_rate * seconds, dtype=numpy.float32)
    for beat in range(0, seconds * 2):
        start = beat * sample_rate // 2
        samples[start:start + 1000] = 0.8
    path = tmp_path / "clicks.wav"
    wavfile.write(path, sample_rate, (samples * 32767).astype(numpy.int16))
    result = analyze_beats(path)
    assert result["bpm"] >= 0
    assert result["beat_count"] >= 1
