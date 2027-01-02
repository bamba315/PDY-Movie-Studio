from pathlib import Path
import shutil
import subprocess

from app.core.config import get_settings
from app.services.job_errors import JobError


def analyze_quality(path: Path) -> dict:
    try:
        import cv2
    except ImportError as exc:
        raise JobError('Quality analysis is not installed. Run: pip install -e ".[analysis]"') from exc

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise JobError("Could not open the video")
    try:
        cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
    except AttributeError:
        cascade = None
    frames = checked = black = flicker = face_missing = 0
    previous = None
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            frames += 1
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            mean = float(gray.mean())
            # Flicker is a jump between neighbouring frames, so every frame counts.
            if previous is not None and abs(mean - previous) > 20:
                flicker += 1
            previous = mean
            # Sample the first frame and then one a second, so short takes are checked too.
            if (frames - 1) % 30:
                continue
            checked += 1
            if mean < 15:
                black += 1
            if cascade is not None and len(cascade.detectMultiScale(gray, 1.1, 4)) == 0:
                face_missing += 1
    finally:
        cap.release()
    if not frames:
        raise JobError("The video has no readable frames")
    black_pct = black / checked * 100
    flicker_pct = flicker / max(1, frames - 1) * 100
    # Faces are reported but not scored: scenery and stylised characters have none to find.
    score = max(0, round(100 - black_pct * 0.5 - flicker_pct * 3, 1))
    return {
        "frames": frames,
        "checked_frames": checked,
        "black_frame_pct": round(black_pct, 1),
        "flicker_pct": round(flicker_pct, 1),
        "face_missing_pct": None if cascade is None else round(face_missing / checked * 100, 1),
        "quality_score": score,
        "status": "pass" if score >= 75 else "review",
    }


def analyze_beats(path: Path) -> dict:
    try:
        import numpy
        from scipy.signal import find_peaks
    except ImportError as exc:
        raise JobError('Beat analysis is not installed. Run: pip install -e ".[analysis]"') from exc
    ffmpeg = get_settings().ffmpeg_path
    if shutil.which(ffmpeg) is None:
        raise JobError("FFmpeg is missing. Install FFmpeg or add it to PATH.")
    result = subprocess.run(
        [
            ffmpeg,
            "-v", "error", "-i", str(path),
            "-f", "s16le", "-ac", "1", "-ar", "22050", "pipe:1",
        ],
        capture_output=True,
    )
    if result.returncode != 0:
        raise JobError(result.stderr.decode(errors="replace")[:300] or "Could not decode audio")
    samples = numpy.frombuffer(result.stdout, dtype="<i2").astype(float) / 32768
    if len(samples) < 22050:
        return {"bpm": 0, "beats": [], "first_beat": 0, "beat_count": 0}
    absolute = numpy.abs(samples)
    kernel = numpy.ones(2205) / 2205
    envelope = numpy.convolve(absolute, kernel, mode="same")
    peaks, _ = find_peaks(
        envelope,
        distance=5512,
        prominence=max(0.01, float(numpy.median(envelope)) * 0.5),
    )
    beats = peaks / 22050
    intervals = numpy.diff(beats)
    intervals = intervals[(intervals >= 0.25) & (intervals <= 2.0)]
    bpm = 60 / float(numpy.median(intervals)) if len(intervals) else 0
    return {
        "bpm": round(bpm, 2),
        "beats": [round(value, 3) for value in beats.tolist()],
        "first_beat": round(float(beats[0]), 3) if len(beats) else 0,
        "beat_count": len(beats),
    }
