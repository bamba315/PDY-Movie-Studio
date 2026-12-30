from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def create_production_shot():
    project = client.post(
        "/api/v1/projects",
        json={"title": "Storyboard Test"},
    )
    assert project.status_code == 201
    project_id = project.json()["id"]

    scene = client.post(
        f"/api/v1/projects/{project_id}/scenes",
        json={"scene_number": 1, "title": "Opening Scene"},
    )
    assert scene.status_code == 201

    scene_id = scene.json()["id"]

    shot = client.post(
        f"/api/v1/projects/{project_id}/scenes/{scene_id}/shots",
        json={"shot_number": 1, "title": "Opening Wide Shot"},
    )
    assert shot.status_code == 201

    return project_id, shot.json()["id"]


def test_create_and_list_storyboard_panels():
    project_id, shot_id = create_production_shot()

    response = client.post(
        f"/api/v1/projects/{project_id}/storyboards",
        json={
            "shot_id": shot_id,
            "panel_number": 1,
            "title": "Establishing Frame",
            "description": "Show the environment before the character appears.",
            "visual_prompt": "Wide cinematic establishing frame",
            "camera_framing": "Extreme wide shot",
        },
    )

    assert response.status_code == 201
    assert response.json()["status"] == "planned"

    listing = client.get(f"/api/v1/projects/{project_id}/storyboards")
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_update_storyboard_panel():
    project_id, shot_id = create_production_shot()

    created = client.post(
        f"/api/v1/projects/{project_id}/storyboards",
        json={
            "shot_id": shot_id,
            "panel_number": 1,
            "title": "First Frame",
        },
    ).json()

    response = client.patch(
        f"/api/v1/projects/{project_id}/storyboards/{created['id']}",
        json={"status": "approved", "camera_framing": "Close-up"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["camera_framing"] == "Close-up"


def test_duplicate_panel_number_is_rejected():
    project_id, shot_id = create_production_shot()

    payload = {
        "shot_id": shot_id,
        "panel_number": 1,
        "title": "First Frame",
    }

    first = client.post(
        f"/api/v1/projects/{project_id}/storyboards",
        json=payload,
    )
    second = client.post(
        f"/api/v1/projects/{project_id}/storyboards",
        json=payload,
    )

    assert first.status_code == 201
    assert second.status_code == 409


def test_storyboard_rejects_shot_from_another_project():
    project_id, other_project_shot_id = create_production_shot()

    another_project = client.post(
        "/api/v1/projects",
        json={"title": "Different Production"},
    ).json()["id"]

    response = client.post(
        f"/api/v1/projects/{another_project}/storyboards",
        json={
            "shot_id": other_project_shot_id,
            "panel_number": 1,
            "title": "Invalid Panel",
        },
    )

    assert response.status_code == 404


def test_delete_storyboard_panel():
    project_id, shot_id = create_production_shot()

    created = client.post(
        f"/api/v1/projects/{project_id}/storyboards",
        json={
            "shot_id": shot_id,
            "panel_number": 1,
            "title": "Frame to Delete",
        },
    ).json()

    deleted = client.delete(
        f"/api/v1/projects/{project_id}/storyboards/{created['id']}"
    )

    assert deleted.status_code == 200
    assert client.get(
        f"/api/v1/projects/{project_id}/storyboards"
    ).json() == []
