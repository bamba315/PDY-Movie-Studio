"""Free music from the Internet Archive, saved as the project's music bed."""

import re

import httpx
from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.core.config import get_settings
from app.services import media_store
from app.services.common import require_project
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Free Music"])

ARCHIVE = "https://archive.org"
AUDIO = (".mp3", ".ogg", ".flac", ".wav", ".m4a")
IDENTIFIER = r"^[A-Za-z0-9][A-Za-z0-9._-]{0,200}$"
# Public domain, CC0, BY and BY-SA. "NC" forbids commercial use and "ND" forbids
# setting the music to picture, so neither is offered.
USABLE = re.compile(r"creativecommons\.org/(publicdomain/|licenses/by(-sa)?/)", re.IGNORECASE)


class MusicImport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier: str = Field(pattern=IDENTIFIER)


def fetch_json(path: str, params=None) -> dict:
    try:
        response = httpx.get(ARCHIVE + path, params=params, timeout=30, follow_redirects=True)
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="The music library could not be reached") from exc


@router.get("/{project_id}/music")
def search_music(project_id: str, q: str = Query(min_length=2, max_length=100)):
    with get_connection() as connection:
        require_project(connection, project_id)
    words = " ".join(re.findall(r"\w+", q))
    if not words:
        raise HTTPException(status_code=422, detail="Search for a word, such as a mood or instrument")
    found = fetch_json("/advancedsearch.php", [
        ("q", f"({words}) AND mediatype:audio AND licenseurl:*creativecommons*"),
        ("fl[]", "identifier"), ("fl[]", "title"), ("fl[]", "creator"), ("fl[]", "licenseurl"),
        ("rows", "60"), ("output", "json"),
    ])
    return [
        {
            "identifier": doc["identifier"],
            "title": str(doc.get("title") or doc["identifier"]),
            "creator": str(doc.get("creator") or "Unknown"),
            "license_url": doc["licenseurl"],
        }
        for doc in found.get("response", {}).get("docs", [])
        if USABLE.search(str(doc.get("licenseurl", "")))
    ][:12]


@router.post("/{project_id}/music", status_code=status.HTTP_201_CREATED)
def import_music(project_id: str, payload: MusicImport):
    with get_connection() as connection:
        require_project(connection, project_id)
    item = fetch_json(f"/metadata/{payload.identifier}")
    details = item.get("metadata", {})
    if not USABLE.search(str(details.get("licenseurl", ""))):
        raise HTTPException(status_code=422, detail="This track's licence does not allow use in a film")
    name = next(
        (str(f["name"]) for f in item.get("files", []) if str(f.get("name", "")).lower().endswith(AUDIO)),
        None,
    )
    if name is None:
        raise HTTPException(status_code=404, detail="This item has no audio file")

    # The stored name keeps the source and licence with the track, for credits.
    licence = "-".join(str(details["licenseurl"]).rstrip("/").split("/")[-2:])
    label = f"{payload.identifier} ({licence}){name[name.rfind('.'):].lower()}"
    relative = media_store.new_relative_path(project_id, label)
    destination = media_store.absolute_path(relative)
    limit = get_settings().max_upload_mb * 1024 * 1024
    complete = False
    try:
        url = f"{ARCHIVE}/download/{payload.identifier}/{httpx.URL(path='/' + name).raw_path.decode()[1:]}"
        with httpx.stream("GET", url, timeout=120, follow_redirects=True) as response:
            response.raise_for_status()
            size = 0
            with destination.open("wb") as handle:
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise HTTPException(status_code=413, detail="The track is too large")
                    handle.write(chunk)
        complete = size > 0
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="The track could not be downloaded") from exc
    finally:
        if not complete:
            destination.unlink(missing_ok=True)
    if not complete:
        raise HTTPException(status_code=502, detail="The track was empty")
    return media_store.register(project_id, "project", project_id, relative, label)
