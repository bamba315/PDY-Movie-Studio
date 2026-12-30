import sqlite3

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def create_scene():
    project = client.post(
        "/api/v1/projects",
        json={"title": "Shot Planning Test"},
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    scene = client.post(
        f"/api/v1/projects/{project_id}/scenes",
        json={"scene_number": 1, "title": "Opening Scene"},
    )
    assert scene.status_code == 201

    return project_id, scene.json()["id"]


def test_create_and_list_shots():
    project_id, scene_id = create_scene()

    created = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json={
            "shot_number": 1,
            "title": "Opening Wide Shot",
            "description": "Establish the environment.",
            "camera_angle": "Wide angle",
            "visual_prompt": "A cinematic establishing shot",
            "duration_seconds": 8,
        },
    )

    assert created.status_code == 201
    assert created.json()["status"] == "planned"
    assert created.json()["shot_number"] == 1

    listing = client.get(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots"
    )

    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_update_shot():
    project_id, scene_id = create_scene()

    created = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json={"shot_number": 1, "title": "Original Shot"},
    ).json()

    response = client.patch(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots/{created['id']}",
        json={
            "title": "Updated Shot",
            "status": "queued",
            "camera_angle": "Close-up",
        },
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Updated Shot"
    assert response.json()["status"] == "queued"


def test_duplicate_shot_number_is_rejected():
    project_id, scene_id = create_scene()

    payload = {"shot_number": 1, "title": "First Shot"}

    first = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json=payload,
    )
    second = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json=payload,
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_shots_require_scene_from_project():
    project_id, scene_id = create_scene()

    other_project = client.post(
        "/api/v1/projects",
        json={"title": "Another Project"},
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{other_project}/scenes/{scene_id}/shots",
        json={"shot_number": 1, "title": "Invalid Shot"},
    )

    assert response.status_code == 404


def test_delete_shot():
    project_id, scene_id = create_scene()

    created = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json={"shot_number": 1, "title": "Shot to Delete"},
    ).json()

    deleted = client.delete(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots/{created['id']}"
    )

    assert deleted.status_code == 200

    listing = client.get(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots"
    )

    assert listing.json() == []


def test_invalid_shot_status_is_rejected():
    project_id, scene_id = create_scene()

    response = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json={
            "shot_number": 1,
            "title": "Invalid Status Shot",
            "status": "unknown",
        },
    )

    assert response.status_code == 422
