from fastapi import APIRouter

from app.services.common import require_project
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Progress"])


@router.get("/{project_id}/progress")
def project_progress(project_id: str):
    shots = "FROM shots JOIN scenes ON scenes.id = shots.scene_id WHERE scenes.project_id = ?"
    with get_connection() as connection:
        require_project(connection, project_id)

        def count(query: str) -> int:
            return connection.execute(query, (project_id,)).fetchone()[0]

        def with_media(owner_type: str, kind: str) -> int:
            return count(
                "SELECT COUNT(DISTINCT owner_id) FROM media WHERE project_id = ? "
                f"AND owner_type = '{owner_type}' AND kind = '{kind}'"
            )

        rows = connection.execute(
            "SELECT status, COUNT(*) AS total FROM jobs WHERE project_id = ? GROUP BY status",
            (project_id,),
        ).fetchall()
        return {
            "scenes": count("SELECT COUNT(*) FROM scenes WHERE project_id = ?"),
            "shots": {"total": count(f"SELECT COUNT(*) {shots}"), "with_video": with_media("shot", "video")},
            "panels": {
                "total": count("SELECT COUNT(*) FROM storyboard_panels WHERE project_id = ?"),
                "with_image": with_media("panel", "image"),
            },
            "characters": {
                "total": count("SELECT COUNT(*) FROM characters WHERE project_id = ?"),
                "with_image": with_media("character", "image"),
            },
            "assets": {
                "total": count("SELECT COUNT(*) FROM assets WHERE project_id = ?"),
                "with_image": with_media("asset", "image"),
            },
            "cues": {
                "total": count("SELECT COUNT(*) FROM audio_cues WHERE project_id = ?"),
                "with_audio": with_media("cue", "audio"),
            },
            "planned_seconds": count(f"SELECT COALESCE(SUM(shots.duration_seconds), 0) {shots}"),
            "jobs": {row["status"]: row["total"] for row in rows},
        }
