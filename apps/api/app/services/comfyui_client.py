"""Blocking ComfyUI client used by the job worker."""

import json
import time
from pathlib import Path
from uuid import uuid4

import httpx

from app.core.config import get_settings
from app.services.job_errors import JobError, RetryableJobError

OUTPUT_KEYS = ("images", "videos", "gifs", "audio")


def load_workflow(name: str, values: dict) -> dict:
    """Read an API-format workflow and fill its {{placeholders}}."""
    path = get_settings().comfyui_workflow_dir / f"{name}.json"
    try:
        workflow = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise JobError(f"Cannot read workflow {path.name}: {exc}") from exc

    def fill(value):
        if isinstance(value, dict):
            return {key: fill(item) for key, item in value.items()}
        if isinstance(value, list):
            return [fill(item) for item in value]
        if isinstance(value, str) and value.startswith("{{") and value.endswith("}}"):
            key = value[2:-2]
            if key not in values:
                raise JobError(f"Workflow {path.name} needs unknown value '{key}'")
            return values[key]
        return value

    return fill(workflow)


class ComfyUIClient:
    def __init__(self):
        self.http = httpx.Client(
            base_url=get_settings().comfyui_base_url.rstrip("/"), timeout=60.0
        )

    def close(self):
        self.http.close()

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        try:
            response = self.http.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            raise RetryableJobError(f"ComfyUI is unreachable: {type(exc).__name__}") from exc
        if response.status_code >= 500:
            raise RetryableJobError(f"ComfyUI returned HTTP {response.status_code}")
        return response

    def upload_image(self, path: Path) -> str:
        with path.open("rb") as handle:
            response = self._request(
                "POST",
                "/upload/image",
                files={"image": (path.name, handle)},
                data={"overwrite": "true"},
            )
        if response.status_code != 200:
            raise JobError(f"ComfyUI rejected the start image: {response.text[:500]}")
        body = response.json()
        folder = body.get("subfolder")
        return f"{folder}/{body['name']}" if folder else body["name"]

    def submit(self, workflow: dict) -> str:
        response = self._request(
            "POST", "/prompt", json={"prompt": workflow, "client_id": uuid4().hex}
        )
        if response.status_code != 200:
            raise JobError(f"ComfyUI rejected the workflow: {_describe(response)}")
        return response.json()["prompt_id"]

    def history(self, prompt_id: str) -> dict | None:
        return self._request("GET", f"/history/{prompt_id}").json().get(prompt_id)

    def is_queued(self, prompt_id: str) -> bool:
        queue = self._request("GET", "/queue").json()
        entries = queue.get("queue_running", []) + queue.get("queue_pending", [])
        return any(entry[1] == prompt_id for entry in entries)

    def cancel(self, prompt_id: str) -> None:
        self._request("POST", "/queue", json={"delete": [prompt_id]})
        self._request("POST", "/interrupt", json={"prompt_id": prompt_id})

    def wait(self, prompt_id: str, check_cancelled) -> list[dict]:
        """Poll until the prompt finishes and return its output file references."""
        deadline = time.monotonic() + get_settings().comfyui_job_timeout_seconds
        while time.monotonic() < deadline:
            check_cancelled(lambda: self.cancel(prompt_id))
            entry = self.history(prompt_id)
            if entry is None and not self.is_queued(prompt_id):
                # It may have finished between the two requests.
                entry = self.history(prompt_id)
                if entry is None:
                    raise RetryableJobError("ComfyUI no longer knows this prompt")
            if entry is not None:
                if entry.get("status", {}).get("status_str") == "error":
                    raise JobError(f"ComfyUI execution failed: {_execution_error(entry)}")
                return [
                    item
                    for node in entry.get("outputs", {}).values()
                    for key in OUTPUT_KEYS
                    for item in node.get(key, [])
                    if isinstance(item, dict) and item.get("type") == "output"
                ]
            time.sleep(get_settings().worker_poll_seconds)
        self.cancel(prompt_id)
        raise JobError("ComfyUI job timed out")

    def download(self, item: dict, destination: Path) -> None:
        params = {key: item.get(key, "") for key in ("filename", "subfolder", "type")}
        response = self._request("GET", "/view", params=params)
        if response.status_code != 200:
            raise RetryableJobError("Could not download the ComfyUI output")
        destination.write_bytes(response.content)


def _describe(response: httpx.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return response.text[:500]
    messages = [
        f"{node.get('class_type')}: {error.get('message')} ({error.get('details')})"
        for node in body.get("node_errors", {}).values()
        for error in node.get("errors", [])
    ]
    return "; ".join(messages)[:1500] or str(body.get("error", body))[:500]


def _execution_error(entry: dict) -> str:
    for kind, data in entry.get("status", {}).get("messages", []):
        if kind == "execution_error":
            return f"{data.get('node_type')}: {data.get('exception_message')}"[:1500]
    return "no details reported"
