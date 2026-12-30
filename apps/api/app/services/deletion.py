"""Delete a record together with everything that belongs to it.

Children go first so foreign keys stay satisfied. Callers supply the
connection, so each deletion commits or rolls back as one transaction.
The existing tables have no ON DELETE CASCADE, hence the explicit deletes.
"""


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

    for table in ("storyboard_panels", "screenplays", "characters"):
        connection.execute(f"DELETE FROM {table} WHERE project_id = ?", (project_id,))

    connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    return True
