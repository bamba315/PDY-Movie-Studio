from uuid import uuid4

from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
PROJECTS = "/api/v1/projects"

def create_test_project():
    response = client.post(
        PROJECTS,
        json={"title": f"Pipeline Test {uuid4().hex[:8]}"},
    )
    assert response.status_code == 201
    return response.json()

def test_screenplay_save_and_retrieve():
    project = create_test_project()
    project_id = project["id"]

    save = client.put(
        f"{PROJECTS}/{project_id}/screenplay",
        json={"content": "FADE IN:\nA new story begins."},
    )

    assert save.status_code == 200
    assert "FADE IN" in save.json()["content"]

    retrieve = client.get(f"{PROJECTS}/{project_id}/screenplay")
    assert retrieve.status_code == 200
    assert retrieve.json()["content"] == "FADE IN:\nA new story begins."

    client.delete(f"{PROJECTS}/{project_id}")

def test_scene_create_update_and_delete():
    project = create_test_project()
    project_id = project["id"]

    created = client.post(
        f"{PROJECTS}/{project_id}/scenes",
        json={
            "scene_number": 1,
            "title": "Opening Scene",
            "location": "Accra",
            "summary": "The story opens.",
            "duration_seconds": 120,
        },
    )

    assert created.status_code == 201
    scene = created.json()
    scene_id = scene["id"]

    updated = client.patch(
        f"{PROJECTS}/{project_id}/scenes/{scene_id}",
        json={"title": "Revised Opening Scene"},
    )

    assert updated.status_code == 200
    assert updated.json()["title"] == "Revised Opening Scene"

    listed = client.get(f"{PROJECTS}/{project_id}/scenes")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    deleted = client.delete(f"{PROJECTS}/{project_id}/scenes/{scene_id}")
    assert deleted.status_code == 204

    client.delete(f"{PROJECTS}/{project_id}")

def test_duplicate_scene_number_rejected():
    project = create_test_project()
    project_id = project["id"]

    payload = {"scene_number": 1, "title": "First Scene"}

    first = client.post(f"{PROJECTS}/{project_id}/scenes", json=payload)
    second = client.post(f"{PROJECTS}/{project_id}/scenes", json=payload)

    assert first.status_code == 201
    assert second.status_code == 409

    client.delete(f"{PROJECTS}/{project_id}")

def test_pipeline_rejects_missing_project():
    response = client.get(f"{PROJECTS}/missing-project/scenes")
    assert response.status_code == 404
