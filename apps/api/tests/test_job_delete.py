from app.services import jobs
from tests.helpers import client, make_project, post


def test_only_finished_unsuccessful_jobs_can_be_deleted():
    base, scene, shot, panel = make_project()
    job = post(f"{base}/jobs", {"type": "shot_video", "target_id": shot})["id"]
    assert client.delete(f"{base}/jobs/{job}").status_code == 409
    client.post(f"{base}/jobs/{job}/cancel")
    assert client.delete(f"{base}/jobs/{job}").status_code == 204
    assert client.delete(f"{base}/jobs/{job}").status_code == 404

    job = post(f"{base}/jobs", {"type": "shot_video", "target_id": shot})["id"]
    client.post(f"{base}/jobs/{job}/cancel")
    assert client.delete(f"{base}/jobs").json() == {"deleted": 1}
    assert client.get(f"{base}/jobs").json() == []
