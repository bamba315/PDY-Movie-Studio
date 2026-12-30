from app.core.config import get_settings
from helpers import PROJECTS, client, make_project, post, upload


def stored_files():
    root = get_settings().media_root
    return {path for path in root.rglob("*") if path.is_file()}


def test_asset_lifecycle():
    base, *_ = make_project()
    asset = post(f"{base}/assets", {"kind": "location", "name": " Market "})
    assert (asset["name"], asset["status"]) == ("Market", "planned")

    duplicate = client.post(f"{base}/assets", json={"kind": "location", "name": "Market"})
    assert duplicate.status_code == 409
    post(f"{base}/assets", {"kind": "prop", "name": "Market"})
    assert len(client.get(f"{base}/assets", params={"kind": "location"}).json()) == 1

    updated = client.patch(f"{base}/assets/{asset['id']}", json={"status": "approved"})
    assert updated.json()["status"] == "approved"
    assert client.delete(f"{base}/assets/{asset['id']}").status_code == 204
    assert client.delete(f"{base}/assets/{asset['id']}").status_code == 404


def test_asset_validation():
    base, *_ = make_project()
    assert client.post(f"{base}/assets", json={"kind": "boat", "name": "x"}).status_code == 422
    assert client.post(f"{base}/assets", json={"kind": "prop", "name": "  "}).status_code == 422
    assert client.get(f"{PROJECTS}/missing/assets").status_code == 404


def test_project_update():
    base, *_ = make_project()
    response = client.patch(base, json={"status": "in_production"})
    assert response.json()["status"] == "in_production"
    assert client.patch(base, json={"title": None}).status_code == 422
    assert client.patch(f"{PROJECTS}/missing", json={"title": "x"}).status_code == 404


def test_null_updates_are_rejected_clearly():
    base, scene, shot, panel = make_project()
    for url in (
        f"{base}/storyboards/{panel}",
        f"{base}/scenes/{scene}",
        f"{base}/scenes/{scene}/shots/{shot}",
    ):
        assert client.patch(url, json={"title": None}).status_code == 422
        assert client.patch(url, json={}).status_code == 400


def test_upload_download_and_delete_media():
    base, _, shot, _ = make_project()
    created = upload(base, "shot", shot, "../../line.wav", b"sound")
    assert created.status_code == 201
    media = created.json()
    assert (media["kind"], media["name"]) == ("audio", "line.wav")

    url = f"{base}/media/{media['id']}"
    assert client.get(f"{url}/file").content == b"sound"
    assert client.delete(url).status_code == 204
    assert client.get(f"{url}/file").status_code == 404


def test_upload_is_validated(monkeypatch):
    base, _, shot, _ = make_project()
    other, _, other_shot, _ = make_project()
    before = stored_files()

    assert upload(base, "shot", shot, "page.html", b"x").status_code == 422
    assert upload(base, "shot", other_shot, "a.wav", b"x").status_code == 404
    assert upload(base, "shot", shot, "a.wav", b"").status_code == 422
    simple = client.post(
        f"{base}/media",
        params={"owner_type": "shot", "owner_id": shot, "filename": "a.wav"},
        content=b"x",
        headers={"Content-Type": "text/plain"},
    )
    assert simple.status_code == 415
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(base, "shot", shot, "a.wav", b"x").status_code == 413
    assert stored_files() == before


def test_deleting_owners_removes_their_files_and_jobs():
    base, scene, shot, panel = make_project()
    before = stored_files()
    assert upload(base, "panel", panel, "frame.png", b"png").status_code == 201
    assert upload(base, "shot", shot, "line.wav", b"wav").status_code == 201
    post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})

    assert client.delete(f"{base}/scenes/{scene}").status_code == 204
    assert stored_files() == before
    assert client.get(f"{base}/media").json() == []
    assert client.get(f"{base}/jobs").json() == []


def test_deleting_project_removes_media_folder():
    base, _, shot, _ = make_project()
    before = stored_files()
    assert upload(base, "shot", shot, "line.wav", b"wav").status_code == 201
    assert client.delete(base).status_code == 204
    assert stored_files() == before


def test_project_shots_listed_in_film_order():
    base, scene, shot, _ = make_project()
    first = post(f"{base}/scenes", {"scene_number": 2, "title": "Later"})["id"]
    later = post(f"{base}/scenes/{first}/shots", {"shot_number": 1, "title": "Later"})["id"]
    assert [row["id"] for row in client.get(f"{base}/shots").json()] == [shot, later]
    assert client.get(f"{PROJECTS}/missing/shots").status_code == 404
