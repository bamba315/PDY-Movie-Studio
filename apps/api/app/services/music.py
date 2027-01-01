import statistics
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import httpx

from app.core.config import get_settings

ALLOWED_LICENSES = (
    "creativecommons.org/publicdomain/",
    "creativecommons.org/licenses/",
)


def _allowed_license(url: str) -> bool:
    url = url.lower()
    return any(part in url for part in ALLOWED_LICENSES)


def _metadata(identifier: str) -> dict:
    response = httpx.get(
        f"https://archive.org/metadata/{identifier}",
        timeout=30,
        follow_redirects=True,
    )
    response.raise_for_status()
    return response.json()


def search_music(query: str) -> dict:
    params = [
        ("q", f"({query}) AND mediatype:audio"),
        ("fl[]", "identifier"),
        ("fl[]", "title"),
        ("fl[]", "description"),
        ("fl[]", "creator"),
        ("fl[]", "licenseurl"),
        ("rows", "50"),
        ("output", "json"),
    ]
    response = httpx.get(
        "https://archive.org/advancedsearch.php",
        params=params,
        timeout=30,
        follow_redirects=True,
    )
    response.raise_for_status()
    docs = response.json()["response"]["docs"]
    results = []
    for doc in docs:
        license_url = str(doc.get("licenseurl", ""))
        if not _allowed_license(license_url):
            continue
        results.append(
            {
                "identifier": doc.get("identifier", ""),
                "title": doc.get("title", ""),
                "description": doc.get("description", ""),
                "creator": doc.get("creator", ""),
                "license_url": license_url,
            }
        )
    return {"results": results}


def download_music(identifier: str, file_name: str) -> dict:
    metadata = _metadata(identifier)
    metadata_info = metadata.get("metadata", {})
    license_url = str(metadata_info.get("licenseurl", ""))
    if not _allowed_license(license_url):
        raise RuntimeError("The selected item does not have a CC/public-domain license.")
    safe_name = Path(file_name).name if file_name else ""
    files = metadata.get("files", [])
    selected = (
        next((item for item in files if item.get("name") == safe_name), None)
        if safe_name
        else next(
            (
                item
                for item in files
                if str(item.get("name", "")).lower().endswith(
                    (".mp3", ".wav", ".ogg", ".flac", ".m4a")
                )
            ),
            None,
        )
    )
    if selected is None:
        raise RuntimeError("The selected file was not found in the item.")
    safe_name = str(selected.get("name", ""))
    if not safe_name.lower().endswith((".mp3", ".wav", ".ogg", ".flac", ".m4a")):
        raise RuntimeError("The selected file is not a supported audio file.")

    output_dir = get_settings().data_dir / "music" / identifier
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / safe_name
    url = f"https://archive.org/download/{identifier}/{quote(safe_name)}"
    with httpx.stream("GET", url, timeout=120, follow_redirects=True) as response:
        response.raise_for_status()
        with output_file.open("wb") as target:
            for chunk in response.iter_bytes():
                target.write(chunk)
    return {
        "identifier": identifier,
        "file_name": safe_name,
        "local_file": str(output_file),
        "license_url": license_url,
    }


def _music_file(identifier: str, file_name: str) -> Path:
    safe_name = Path(file_name).name
    path = get_settings().data_dir / "music" / identifier / safe_name
    if not path.exists():
        raise RuntimeError("Music file is not downloaded.")
    return path


def analyze_music(identifier: str, file_name: str) -> dict:
    music_file = _music_file(identifier, file_name)
    settings = get_settings()
    python_exe = settings.beat_python_exe or sys.executable
    output_file = music_file.with_suffix(".beats")
    command = [
        python_exe,
        "-m",
        "beat_this.cli",
        str(music_file),
        "-o",
        str(output_file),
        "--gpu=-1",
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    beats = []
    downbeats = []
    for line in output_file.read_text(encoding="utf-8").splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        time = float(parts[0])
        number = int(parts[1])
        beats.append(time)
        if number == 1:
            downbeats.append(time)
    intervals = [b - a for a, b in zip(beats, beats[1:]) if b > a]
    bpm = round(60 / statistics.median(intervals), 2) if intervals else 0
    return {
        "identifier": identifier,
        "file_name": file_name,
        "bpm": bpm,
        "beats": beats,
        "downbeats": downbeats,
        "first_downbeat": downbeats[0] if downbeats else 0,
    }
