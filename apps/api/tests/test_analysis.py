import numpy
from helpers import client, make_project, post, upload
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


def test_short_black_take_is_checked_and_flagged(tmp_path):
    import cv2

    path = tmp_path / "black.avi"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 24, (320, 240))
    for _ in range(10):
        writer.write(numpy.zeros((240, 320, 3), dtype=numpy.uint8))
    writer.release()
    result = analyze_quality(path)
    assert result["checked_frames"] == 1
    assert result["black_frame_pct"] == 100
    assert result["status"] == "review"


def clicks(tmp_path):
    """Four seconds of clicks at 120 beats a minute, as WAV bytes."""
    samples = numpy.zeros(44100 * 4, dtype=numpy.int16)
    for start in range(0, len(samples), 22050):
        samples[start:start + 1000] = 26000
    path = tmp_path / "clicks.wav"
    wavfile.write(path, 44100, samples)
    return path.read_bytes()


def test_beat_route_saves_the_tempo_without_outdating_the_audio(tmp_path):
    base, _, _, _ = make_project()
    cue = post(f"{base}/cues", {"kind": "music", "text": "Theme"})["id"]
    other = post(f"{base}/cues", {"kind": "music", "text": "Other"})["id"]
    media = upload(base, "cue", cue, "theme.wav", clicks(tmp_path)).json()["id"]
    status = lambda: next(c for c in client.get(f"{base}/cues").json() if c["id"] == cue)
    before = status()["status"]

    response = client.post(f"{base}/cues/{cue}/beats", json={"media_id": media})

    assert response.status_code == 200, response.text
    assert response.json()["saved"]
    assert status()["bpm"] == round(response.json()["bpm"])
    assert status()["status"] == before
    assert client.post(f"{base}/cues/{other}/beats", json={"media_id": media}).status_code == 404


def test_analysis_routes_reject_what_they_cannot_read():
    base, _, shot, _ = make_project()
    video = upload(base, "shot", shot, "broken.mp4", b"not a video").json()["id"]

    assert client.post(f"{base}/quality/analyze", json={"media_id": video}).status_code == 422
    assert client.post(f"{base}/quality/analyze", json={"media_id": "missing"}).status_code == 404
