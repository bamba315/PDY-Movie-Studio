"""Which characters appear in a shot, so they can be drawn the same way each time."""

import re

from app.services import media_store

MAX_REFERENCES = 3


def shot_cast(connection, shot, *texts) -> list[dict]:
    """Characters named in the shot (or speaking in it), with their reference image."""
    words = " ".join(
        str(part) for part in (shot["title"], shot["description"], shot["visual_prompt"], *texts) if part
    )
    speakers = {
        row["character_id"]
        for row in connection.execute(
            "SELECT character_id FROM audio_cues WHERE shot_id = ?", (shot["id"],)
        )
    }
    project = connection.execute(
        "SELECT project_id FROM scenes WHERE id = ?", (shot["scene_id"],)
    ).fetchone()
    cast = []
    for row in connection.execute(
        "SELECT * FROM characters WHERE project_id = ? ORDER BY name", (project["project_id"],)
    ):
        named = re.search(rf"(?<!\w){re.escape(row['name'])}(?!\w)", words, re.IGNORECASE)
        if named or row["id"] in speakers:
            image = media_store.latest(connection, "character", row["id"], "image")
            cast.append({
                "name": row["name"],
                "look": row["visual_prompt"] or row["description"],
                "image": image["path"] if image else None,
            })
    return cast


def describe(cast: list[dict]) -> str:
    return "; ".join(f"{person['name']}: {person['look']}" for person in cast if person["look"])
