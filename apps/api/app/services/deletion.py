"""Delete a record together with everything that belongs to it.

Children go first so foreign keys stay satisfied. Callers supply the
connection, so each deletion commits or rolls back as one transaction.
The existing tables have no ON DELETE CASCADE, hence the explicit deletes.
"""

from app.services.media_store import OWNER_TABLES

JOB_TARGET_TABLES = {
    "character_reference": "characters",
    "asset_reference": "assets",
    "storyboard_image": "storyboard_panels",
    "shot_video": "shots",
    "blender_render": "shots",
    "assemble_film": "projects",
    "cue_audio": "audio_cues",
}


def prune_orphans(connection) -> list[str]:
    """Drop media and jobs whose owner is gone. Returns files to remove."""
    paths = []
    for owner_type, table in OWNER_TABLES.items():
        condition = f"owner_type = ? AND owner_id NOT IN (SELECT id FROM {table})"
        rows = connection.execute(
            f"SELECT path FROM media WHERE {condition}", (owner_type,)
        ).fetchall()
        paths += [row["path"] for row in rows]
        connection.execute(f"DELETE FROM media WHERE {condition}", (owner_type,))

    for job_type, table in JOB_TARGET_TABLES.items():
        connection.execute(
            f"DELETE FROM jobs WHERE type = ? AND target_id NOT IN (SELECT id FROM {table})",
            (job_type,),
        )
    return paths


def delete_shot_records(connection, scene_id: str, shot_id: str) -> bool:
    shot = connection.execute(
        "SELECT id FROM shots WHERE id = ? AND scene_id = ?",
        (shot_id, scene_id),
    ).fetchone()

    if shot is None:
        return False

    connection.execute("DELETE FROM storyboard_panels WHERE shot_id = ?", (shot_id,))
    connection.execute("DELETE FROM shots WHERE id = ?", (shot_id,))
    return True


def delete_scene_records(connection, project_id: str, scene_id: str) -> bool:
    scene = connection.execute(
        "SELECT id FROM scenes WHERE id = ? AND project_id = ?",
        (scene_id, project_id),
    ).fetchone()

    if scene is None:
        return False

    shots = connection.execute(
        "SELECT id FROM shots WHERE scene_id = ?", (scene_id,)
    ).fetchall()

    for shot in shots:
        delete_shot_records(connection, scene_id, shot["id"])

    connection.execute("DELETE FROM scenes WHERE id = ?", (scene_id,))
    return True


def delete_project_records(connection, project_id: str) -> bool:
    project = connection.execute(
        "SELECT id FROM projects WHERE id = ?", (project_id,)
    ).fetchone()

    if project is None:
        return False

    scenes = connection.execute(
        "SELECT id FROM scenes WHERE project_id = ?", (project_id,)
    ).fetchall()

    for scene in scenes:
        delete_scene_records(connection, project_id, scene["id"])

    for table in (
        "storyboard_panels", "screenplays", "characters", "assets", "jobs", "media"
    ):
        connection.execute(f"DELETE FROM {table} WHERE project_id = ?", (project_id,))

    connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return True
