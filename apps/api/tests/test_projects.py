from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
API = "/api/v1/projects"


def test_create_project():
    title = f"Test Production {uuid4().hex[:8]}"

    response = client.post(
        API,
        json={
            "title": title,
            "description": "Production API integration test",
            "genre": "Animation",
        },
    )

    assert response.status_code == 201

    project = response.json()

    assert project["title"] == title
    assert project["genre"] == "Animation"
    assert project["status"] == "draft"
    assert project["id"]

    # Clean up the test project
    delete_response = client.delete(f"{API}/{project['id']}")
    assert delete_response.status_code == 204


def test_list_projects():
    response = client.get(API)

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_project_not_found():
    response = client.get(f"{API}/non-existent-project")

    assert response.status_code == 404


def test_project_validation():
    response = client.post(
        API,
        json={"title": ""},
    )

    assert response.status_code == 422
