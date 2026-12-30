from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def create_project():
    response = client.post(
        "/api/v1/projects",
        json={"title": "Character Bible Test Project", "genre": "Animation"},
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_character_create_list_update_delete():
    project_id = create_project()
    base = f"/api/v1/projects/{project_id}/characters"

    created = client.post(
        base,
        json={
            "name": "Amara",
            "role": "protagonist",
            "description": "A young explorer.",
            "visual_prompt": "Consistent character design, blue jacket.",
            "voice_description": "Calm, confident voice.",
        },
    )
    assert created.status_code == 201
    character_id = created.json()["id"]
    assert created.json()["name"] == "Amara"

    listed = client.get(base)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    updated = client.patch(
        f"{base}/{character_id}",
        json={"description": "An experienced young explorer."},
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "An experienced young explorer."

    deleted = client.delete(f"{base}/{character_id}")
    assert deleted.status_code == 200
    assert client.get(base).json() == []


def test_duplicate_character_name_rejected():
    project_id = create_project()
    url = f"/api/v1/projects/{project_id}/characters"

    assert client.post(url, json={"name": "Kofi"}).status_code == 201
    duplicate = client.post(url, json={"name": "Kofi"})
    assert duplicate.status_code == 409


def test_characters_require_existing_project():
    response = client.get("/api/v1/projects/nonexistent-project/characters")
    assert response.status_code == 404


def test_empty_character_update_rejected():
    project_id = create_project()
    created = client.post(
        f"/api/v1/projects/{project_id}/characters",
        json={"name": "Nana"},
    )
    character_id = created.json()["id"]

    response = client.patch(
        f"/api/v1/projects/{project_id}/characters/{character_id}",
        json={},
    )
    assert response.status_code == 400
