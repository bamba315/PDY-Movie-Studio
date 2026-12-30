from fastapi.testclient import TestClient

from app.main import app
from app.services.project_database import get_connection


client = TestClient(app)
PROJECTS = "/api/v1/projects"
TABLES = ("screenplays", "characters", "scenes", "shots", "storyboard_panels")


def post(url, body):
    response = client.post(url, json=body)
    assert response.status_code == 201
    return response.json()["id"]


def create_full_project():
    project = post(PROJECTS, {"title": "Deletion Test"})
    base = f"{PROJECTS}/{project}"
    saved = client.put(f"{base}/screenplay", json={"content": "FADE IN:"})
    assert saved.status_code == 200
    post(f"{base}/characters", {"name": "Ama"})
    scene = post(f"{base}/scenes", {"scene_number": 1, "title": "Scene"})
    shot = post(f"{base}/scenes/{scene}/shots", {"shot_number": 1, "title": "Shot"})
    post(f"{base}/storyboards", {"shot_id": shot, "panel_number": 1, "title": "Panel"})
    return project, scene, shot


def row_counts():
    with get_connection() as connection:
        return {
            table: connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in TABLES
        }


def added_since(before):
    return {table: count - before[table] for table, count in row_counts().items()}


def test_delete_project_removes_all_child_records():
    before = row_counts()
    project, _, _ = create_full_project()

    assert client.delete(f"{PROJECTS}/{project}").status_code == 204
    assert added_since(before) == dict.fromkeys(TABLES, 0)


def test_delete_project_leaves_other_projects_alone():
    doomed, _, _ = create_full_project()
    before = row_counts()
    create_full_project()

    assert client.delete(f"{PROJECTS}/{doomed}").status_code == 204
    assert added_since(before) == dict.fromkeys(TABLES, 0)


def test_delete_scene_removes_its_shots_and_panels():
    before = row_counts()
    project, scene, _ = create_full_project()

    assert client.delete(f"{PROJECTS}/{project}/scenes/{scene}").status_code == 204
    added = added_since(before)
    assert (added["scenes"], added["shots"], added["storyboard_panels"]) == (0, 0, 0)


def test_delete_shot_removes_its_panels():
    before = row_counts()
    project, scene, shot = create_full_project()

    response = client.delete(f"{PROJECTS}/{project}/scenes/{scene}/shots/{shot}")

    assert response.status_code == 200
    added = added_since(before)
    assert (added["shots"], added["storyboard_panels"]) == (0, 0)


def test_delete_scene_through_wrong_project_changes_nothing():
    _, scene, _ = create_full_project()
    other = post(PROJECTS, {"title": "Other"})
    before = row_counts()

    assert client.delete(f"{PROJECTS}/{other}/scenes/{scene}").status_code == 404
    assert added_since(before) == dict.fromkeys(TABLES, 0)
