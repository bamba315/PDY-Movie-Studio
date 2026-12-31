"""Looks a production can be made in. The same words go into every image and video."""

STYLES = {
    "3d": "polished 3D animated feature film, expressive characters, rich colour, "
          "soft global illumination, detailed textures",
    "anime": "hand-drawn anime feature, clean line art, lush painted backgrounds",
    "painted": "painterly storybook illustration, visible brush strokes, warm light",
    "realistic": "photorealistic cinematic film still, natural light, shallow depth of field, "
                 "detailed skin texture",
}


def project_style(connection, project_id: str) -> str:
    row = connection.execute(
        "SELECT visual_style FROM projects WHERE id = ?", (project_id,)
    ).fetchone()
    return STYLES.get(row["visual_style"], "") if row else ""
