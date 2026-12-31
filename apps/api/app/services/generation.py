"""Handlers that turn a queued job into stored media."""

import random
import shutil
import tempfile
from pathlib import Path

from app.core.config import get_settings
from app.services import cast, ltx, media_store
from app.services.comfyui_client import ComfyUIClient, load_workflow
from app.services.job_errors import JobError
from app.services.processes import run_tool
from app.services.project_database import get_connection
from app.services.styles import project_style

NEGATIVE_PROMPT = "blurry, low quality, distorted, extra limbs, watermark, text"

IMAGE_TARGETS = {
    "character_reference": ("character", "characters"),
    "asset_reference": ("asset", "assets"),
    "storyboard_image": ("panel", "storyboard_panels"),
}


def fetch(connection, query: str, *values):
    row = connection.execute(query, values).fetchone()
    if row is None:
        raise JobError("The item this job was created for no longer exists")
    return row


def join_prompt(*parts) -> str:
    return ", ".join(part.strip() for part in parts if part and part.strip())


def image_prompt(job_type: str, row, style: str | None, framing: str = "full_body") -> str:
    if job_type == "character_reference" and framing == "close_up":
        return join_prompt(
            "extreme close-up portrait, face filling the frame, sharp focus, "
            "soft directional light, finely detailed skin texture with visible pores",
            row["name"], row["visual_prompt"] or row["description"], style,
        )
    if job_type == "character_reference":
        return join_prompt(
            "character reference sheet, full body, neutral background",
            row["name"], row["visual_prompt"] or row["description"], style,
        )
    if job_type == "asset_reference":
        return join_prompt(
            f"{row['kind']} concept art", row["name"],
            row["visual_prompt"] or row["description"], style,
        )
    return join_prompt(
        row["visual_prompt"] or row["description"] or row["title"],
        row["camera_framing"], style,
    )


def settle_seed(job: dict) -> int:
    """Keep the seed with the job so a result can be reproduced."""
    if job["params"].get("seed") is None:
        job["params"]["seed"] = random.randrange(2**32)
        job["save_params"]()
    return job["params"]["seed"]


def add_references(workflow: dict, filenames: list[str]) -> dict:
    """Condition the edit model on each uploaded reference picture."""
    positive, negative = ["4", 0], ["5", 0]
    for index, filename in enumerate(filenames):
        load, scale, encode, plus, minus = (str(100 + index * 10 + n) for n in range(5))
        workflow[load] = {"class_type": "LoadImage", "inputs": {"image": filename}}
        workflow[scale] = {"class_type": "ImageScaleToTotalPixels", "inputs": {
            "image": [load, 0], "upscale_method": "lanczos", "megapixels": 1.0, "resolution_steps": 1}}
        workflow[encode] = {"class_type": "VAEEncode", "inputs": {"pixels": [scale, 0], "vae": ["3", 0]}}
        for key, source in ((plus, positive), (minus, negative)):
            workflow[key] = {"class_type": "ReferenceLatent", "inputs": {
                "conditioning": source, "latent": [encode, 0]}}
        positive, negative = [plus, 0], [minus, 0]
    workflow["10"]["inputs"]["positive"] = positive
    workflow["10"]["inputs"]["negative"] = negative
    return workflow


def run_comfy(job: dict, workflow_name: str, values: dict, start_image: Path | None,
              kind: str, owner_type: str, context, references: list[Path] = (),
              upload_as: str = "start_image", adjust=None) -> dict:
    client = ComfyUIClient()
    try:
        prompt_id = job["engine_ref"]
        # After a restart, reattach to work ComfyUI already has.
        if prompt_id and not (client.history(prompt_id) or client.is_queued(prompt_id)):
            prompt_id = None
        if not prompt_id:
            if start_image:
                values[upload_as] = client.upload_image(start_image)
            workflow = load_workflow(workflow_name, values)
            if references:
                add_references(workflow, [client.upload_image(path) for path in references])
            if adjust:
                adjust(client, workflow)
            prompt_id = client.submit(workflow)
            context.set_engine_ref(prompt_id)
        context.progress(0.1)

        outputs = [
            item for item in client.wait(prompt_id, context.check_cancelled)
            if media_store.kind_for(item.get("filename", "")) == kind
        ]
        if not outputs:
            raise JobError(f"ComfyUI finished without producing a {kind}")
        context.progress(0.9)

        relative = media_store.new_relative_path(job["project_id"], outputs[0]["filename"])
        client.download(outputs[0], media_store.absolute_path(relative))
    finally:
        client.close()

    context.check_cancelled()
    return media_store.register(
        job["project_id"], owner_type, job["target_id"], relative,
        outputs[0]["filename"], job["id"],
    )


def generate_image(job: dict, context) -> None:
    owner_type, table = IMAGE_TARGETS[job["type"]]
    people = []
    with get_connection() as connection:
        row = fetch(connection, f"SELECT * FROM {table} WHERE id = ?", job["target_id"])
        style = project_style(connection, job["project_id"])
        if job["type"] == "storyboard_image":
            shot = fetch(connection, "SELECT * FROM shots WHERE id = ?", row["shot_id"])
            people = cast.shot_cast(
                connection, shot, row["title"], row["description"], row["visual_prompt"]
            )

    params = job["params"]
    settings = get_settings()
    square = job["type"] != "storyboard_image"
    fast = settings.image_engine == "z_image"
    values = {
        "checkpoint": settings.comfyui_image_checkpoint,
        "image_model": settings.comfyui_image_model,
        "text_encoder": settings.comfyui_image_text_encoder,
        "vae": settings.comfyui_image_vae,
        "detail_scale": settings.image_detail_scale,
        "prompt": image_prompt(
            job["type"], row, params.get("style") or style,
            params.get("framing") or "full_body"
        ),
        "negative_prompt": params.get("negative_prompt") or NEGATIVE_PROMPT,
        "width": params.get("width") or (1024 if square else 1344),
        "height": params.get("height") or (1024 if square else 768),
        "steps": params.get("steps") or (8 if fast else 30),
        "seed": settle_seed(job),
    }
    workflow = "image" if fast else "image_sdxl"
    values["prompt"] = join_prompt(values["prompt"], cast.describe(people))
    pictures = [person for person in people if person["image"]][:cast.MAX_REFERENCES]
    references = []
    if pictures and settings.character_references:
        workflow = "reference_image"
        references = [media_store.absolute_path(person["image"]) for person in pictures]
        keep = " ".join(
            f"{person['name']} is the person in reference image {number}."
            for number, person in enumerate(pictures, 1)
        )
        values.update({
            "reference_model": settings.comfyui_reference_model,
            "reference_vae": settings.comfyui_reference_vae,
            "steps": params.get("steps") or 4,
            "prompt": f"{values['prompt']}. {keep} Keep each face, skin mark and hairstyle unchanged.",
        })
    record = run_comfy(job, workflow, values, None, "image", owner_type, context, references)

    if job["type"] == "storyboard_image":
        with get_connection() as connection:
            connection.execute(
                "UPDATE storyboard_panels SET image_path = ? WHERE id = ?",
                (record["path"], job["target_id"]),
            )


def frame_count(seconds: int, fps: int) -> int:
    """Wan needs 4n+1 frames."""
    return (seconds * fps) // 4 * 4 + 1


def generate_video(job: dict, context) -> None:
    settings = get_settings()
    params = job["params"]
    with get_connection() as connection:
        shot = fetch(connection, "SELECT * FROM shots WHERE id = ?", job["target_id"])
        panels = connection.execute(
            "SELECT id FROM storyboard_panels WHERE shot_id = ? ORDER BY panel_number",
            (shot["id"],),
        ).fetchall()
        images = [media_store.latest(connection, "panel", panel["id"], "image") for panel in panels]
        frames = [media_store.absolute_path(image["path"]) for image in images if image]
        people = cast.shot_cast(connection, shot)
        style = params.get("style") or project_style(connection, job["project_id"])
        engine = connection.execute(
            "SELECT video_engine FROM projects WHERE id = ?", (job["project_id"],)
        ).fetchone()["video_engine"]
        lines = connection.execute(
            "SELECT audio_cues.text, characters.name AS speaker FROM audio_cues "
            "LEFT JOIN characters ON characters.id = audio_cues.character_id "
            "WHERE audio_cues.shot_id = ? AND audio_cues.kind = 'dialogue' "
            "ORDER BY audio_cues.start_offset, audio_cues.created_at",
            (shot["id"],),
        ).fetchall()

    seconds = shot["duration_seconds"] or settings.video_max_seconds
    values = {
        "prompt": join_prompt(
            shot["visual_prompt"] or shot["description"] or shot["title"],
            shot["camera_angle"], cast.describe(people), style,
        ),
        "negative_prompt": params.get("negative_prompt") or NEGATIVE_PROMPT,
        "width": params.get("width") or 1280,
        "height": params.get("height") or 704,
        "frames": frame_count(seconds, settings.video_fps),
        "fps": settings.video_fps,
        "steps": params.get("steps") or 20,
        "seed": settle_seed(job),
    }
    start = frames[0] if frames else None

    if engine == "ltx":
        # A second storyboard picture is where the shot should end.
        end = frames[-1] if len(frames) > 1 else None
        width, height = (max(64, values[key] // 64 * 64) for key in ("width", "height"))
        spoken = " ".join(
            f'{line["speaker"] or "A narrator"} says: "{line["text"]}"' for line in lines
        )
        values.update({
            "prompt": f"{values['prompt']}. {spoken}".strip(),
            "half_width": width // 2,
            "half_height": height // 2,
            # The name records that the clip speaks, so the voice track is not doubled.
            "prefix": "pdy/ltxtalk" if spoken else "pdy/ltx",
            "ltx_model": settings.ltx_model,
            "ltx_text_encoder": settings.ltx_text_encoder,
            "ltx_video_vae": settings.ltx_video_vae,
            "ltx_audio_vae": settings.ltx_audio_vae,
            "ltx_upscaler": settings.ltx_upscaler,
        })

        def pin_frames(client, workflow):
            ltx.add_frames(
                workflow, start and client.upload_image(start),
                end and client.upload_image(end), width, height,
            )

        run_comfy(job, "video_ltx", values, None, "video", "shot", context, adjust=pin_frames)
        return

    values.update({
        "video_model": settings.comfyui_video_model,
        "text_encoder": settings.comfyui_video_text_encoder,
        "vae": settings.comfyui_video_vae,
    })
    workflow = "video_from_image" if start else "video"
    run_comfy(job, workflow, values, start, "video", "shot", context)


def upscale_video(job: dict, context) -> None:
    """Sharpen a shot's latest video to 1080p."""
    with get_connection() as connection:
        video = media_store.latest(connection, "shot", job["target_id"], "video")
    if video is None:
        raise JobError("This shot has no video to sharpen")
    settings = get_settings()
    values = {
        "upscale_model": settings.comfyui_upscale_model,
        "width": job["params"].get("width") or 1920,
        "prefix": "pdy/sharp_ltxtalk" if "ltxtalk" in video["name"] else "pdy/sharp",
    }
    run_comfy(
        job, "video_upscale", values, media_store.absolute_path(video["path"]),
        "video", "shot", context, upload_as="video",
    )


def render_blender(job: dict, context) -> None:
    settings = get_settings()
    params = job["params"]
    with get_connection() as connection:
        source = fetch(
            connection,
            "SELECT * FROM media WHERE id = ? AND project_id = ? AND kind = 'model'",
            params.get("source_media_id"), job["project_id"],
        )

    start = params.get("frame_start")
    end = params.get("frame_end")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        script = work / "render.py"
        # Force a PNG sequence whatever output format the .blend file uses.
        script.write_text(
            "import bpy\n"
            "scene = bpy.context.scene\n"
            "settings = scene.render.image_settings\n"
            "if hasattr(settings, 'media_type'):\n"
            "    settings.media_type = 'IMAGE'\n"
            "settings.file_format = 'PNG'\n"
            f"scene.render.filepath = {str(work / 'frame_')!r}\n"
            + (f"scene.frame_start = {start}\n" if start is not None else "")
            + (f"scene.frame_end = {end}\n" if end is not None else "")
            + "bpy.ops.render.render(animation=True)\n",
            encoding="utf-8",
        )
        run_tool(
            [
                settings.blender_path, "--background", "--factory-startup",
                "--disable-autoexec", str(media_store.absolute_path(source["path"])),
                "--python-exit-code", "1", "--python", str(script),
            ],
            context.check_cancelled,
        )
        frames = sorted(work.glob("frame_*.png"))
        if not frames:
            raise JobError("Blender finished without rendering any frames")
        context.progress(0.8)

        listing = work / "frames.txt"
        listing.write_text(
            "".join(f"file '{frame.name}'\nduration {1 / settings.video_fps}\n" for frame in frames),
            encoding="utf-8",
        )
        output = work / "render.mp4"
        run_tool(
            [
                settings.ffmpeg_path, "-y", "-f", "concat", "-safe", "0",
                "-i", listing.name,
                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p",
                "-r", str(settings.video_fps), "-c:v", "libx264", output.name,
            ],
            context.check_cancelled,
            cwd=work,
        )
        relative = media_store.new_relative_path(job["project_id"], output.name)
        shutil.move(output, media_store.absolute_path(relative))

    media_store.register(
        job["project_id"], "shot", job["target_id"], relative, "blender_render.mp4", job["id"]
    )
