from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
PROJECTS = "/api/v1/projects"


def post(url, body):
    response = client.post(url, json=body)
    assert response.status_code == 201, response.text
    return response.json()


def make_project():
    """A project with one scene, shot and storyboard panel."""
    project = post(PROJECTS, {"title": "Studio Test"})["id"]
    base = f"{PROJECTS}/{project}"
    scene = post(f"{base}/scenes", {"scene_number": 1, "title": "Scene"})["id"]
    shot = post(
        f"{base}/scenes/{scene}/shots",
        {"shot_number": 1, "title": "Shot", "duration_seconds": 2},
    )["id"]
    panel = post(
        f"{base}/storyboards", {"shot_id": shot, "panel_number": 1, "title": "Panel"}
    )["id"]
    return base, scene, shot, panel


def upload(base, owner_type, owner_id, filename, content):
    return client.post(
        f"{base}/media",
        params={"owner_type": owner_type, "owner_id": owner_id, "filename": filename},
        content=content,
        headers={"Content-Type": "application/octet-stream"},
    )
