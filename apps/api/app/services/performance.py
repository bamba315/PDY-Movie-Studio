"""Jobs that change how a character looks or sounds in an existing take."""

import shutil
import tempfile
from pathlib import Path

from app.core.config import get_settings
from app.services import aitools, cast, media_store
from app.services.generation import fetch
from app.services.job_errors import JobError
from app.services.processes import run_tool
from app.services.project_database import get_connection

VOICE_SCRIPT = """import sys, torch
from openvoice import se_extractor
from openvoice.api import BaseSpeakerTTS, ToneColorConverter
reference, text_file, speed, output, work = sys.argv[1:]
device = "cuda" if torch.cuda.is_available() else "cpu"
base, converter = "checkpoints/base_speakers/EN", "checkpoints/converter"
tts = BaseSpeakerTTS(f"{base}/config.json", device=device)
tts.load_ckpt(f"{base}/checkpoint.pth")
tone = ToneColorConverter(f"{converter}/config.json", device=device, enable_watermark=False)
tone.load_ckpt(f"{converter}/checkpoint.pth")
source_voice = torch.load(f"{base}/en_default_se.pth", map_location=device)
target_voice, _ = se_extractor.get_se(reference, tone, target_dir=f"{work}/reference", vad=True)
text = open(text_file, encoding="utf-8").read()
spoken = f"{work}/spoken.wav"
tts.tts(text, spoken, speaker="default", language="English", speed=float(speed))
tone.convert(spoken, source_voice, target_voice, output_path=output)
"""


# LivePortrait asks for half precision even with it switched off, which a
# processor refuses. Without a graphics card, take that request out.
NO_GPU_SCRIPT = """import contextlib, runpy, sys, torch
torch.autocast = lambda *args, **kwargs: contextlib.nullcontext()
sys.path.insert(0, ".")
sys.argv[0] = "inference.py"
runpy.run_path("inference.py", run_name="__main__")
"""


def take_of(connection, shot_id: str) -> Path:
    video = media_store.latest(connection, "shot", shot_id, "video")
    if video is None:
        raise JobError("This shot has no video yet. Generate or upload one first.")
    return media_store.absolute_path(video["path"])


def cast_file(connection, shot, kind: str, missing: str) -> Path:
    """The newest file of one kind belonging to a character in this shot."""
    names = [person["name"] for person in cast.shot_cast(connection, shot)]
    for name in names:
        row = connection.execute(
            "SELECT media.path FROM media JOIN characters ON characters.id = media.owner_id "
            "JOIN scenes ON scenes.project_id = characters.project_id "
            "WHERE scenes.id = ? AND characters.name = ? AND media.kind = ? "
            "ORDER BY media.created_at DESC, media.rowid DESC LIMIT 1",
            (shot["scene_id"], name, kind),
        ).fetchone()
        if row:
            return media_store.absolute_path(row["path"])
    raise JobError(missing)


def keep(job: dict, context, owner_type: str, output: Path, name: str) -> None:
    if not output.is_file():
        raise JobError("The tool finished without producing a file")
    context.check_cancelled()
    relative = media_store.new_relative_path(job["project_id"], name)
    shutil.move(output, media_store.absolute_path(relative))
    media_store.register(
        job["project_id"], owner_type, job["target_id"], relative, name, job["id"]
    )


def lip_sync(job: dict, context) -> None:
    """Move the mouth in a shot's take to match its dialogue."""
    python, source = aitools.locate("lipsync")
    with get_connection() as connection:
        take = take_of(connection, job["target_id"])
        lines = []
        for cue in connection.execute(
            "SELECT id, start_offset FROM audio_cues WHERE shot_id = ? AND kind = 'dialogue' "
            "ORDER BY start_offset, created_at",
            (job["target_id"],),
        ).fetchall():
            audio = media_store.latest(connection, "cue", cue["id"], "audio")
            if audio:
                lines.append((media_store.absolute_path(audio["path"]), cue["start_offset"]))
    if not lines:
        raise JobError("Generate this shot's dialogue audio first")

    ffmpeg = get_settings().ffmpeg_path
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        speech = work / "speech.wav"
        inputs, filters = [], []
        for index, (path, start) in enumerate(lines):
            inputs += ["-i", str(path)]
            filters.append(f"[{index}:a]adelay={int(start * 1000)}:all=1[a{index}]")
        labels = "".join(f"[a{index}]" for index in range(len(lines)))
        filters.append(f"{labels}amix=inputs={len(lines)}:normalize=0[out]")
        run_tool(
            [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]", str(speech)],
            context.check_cancelled,
        )
        settings_file = work / "inference.yaml"
        settings_file.write_text(
            f"task_0:\n  video_path: '{take.resolve().as_posix()}'\n"
            f"  audio_path: '{speech.as_posix()}'\n",
            encoding="utf-8",
        )
        context.progress(0.1)
        models = source / "models" / "musetalkV15"
        aitools.run("lipsync", [
            "-m", "scripts.inference", "--inference_config", str(settings_file),
            "--result_dir", str(work / "results"),
            "--unet_model_path", str(models / "unet.pth"),
            "--unet_config", str(models / "musetalk.json"),
            "--whisper_dir", str(source / "models" / "whisper"),
            "--version", "v15", "--ffmpeg_path", aitools.ffmpeg_folder(),
            "--output_vid_name", "result.mp4",
        ], context.check_cancelled)
        result = work / "results" / "v15" / "result.mp4"
        if not result.is_file():
            raise JobError("Lip sync found no face it could follow in this take")
        # The film plays the dialogue cues itself, so the picture is kept silent.
        silent = work / "silent.mp4"
        run_tool([ffmpeg, "-y", "-i", str(result), "-an", "-c:v", "copy", str(silent)],
                 context.check_cancelled)
        keep(job, context, "shot", silent, "lipsync.mp4")


def swap_face(job: dict, context) -> None:
    """Put a cast member's reference face on the person in a shot's take."""
    aitools.locate("faceswap")
    with get_connection() as connection:
        shot = fetch(connection, "SELECT * FROM shots WHERE id = ?", job["target_id"])
        take = take_of(connection, shot["id"])
        face = cast_file(connection, shot, "image",
                         "No character in this shot has a reference picture. Add one in Cast.")
        spoken = media_store.latest(connection, "shot", shot["id"], "video")["name"]
    with tempfile.TemporaryDirectory() as folder:
        output = Path(folder) / "result.mp4"
        aitools.run("faceswap", [
            "facefusion.py", "headless-run",
            "--source-paths", str(face.resolve()),
            "--target-path", str(take.resolve()),
            "--output-path", str(output),
            "--processors", "face_swapper",
            "--execution-providers", "cuda" if aitools.has_gpu() else "cpu",
        ], context.check_cancelled)
        # The name records that the clip speaks, as the original did.
        name = "faceswap_ltxtalk.mp4" if "ltxtalk" in spoken else "faceswap.mp4"
        keep(job, context, "shot", output, name)


def animate_expression(job: dict, context) -> None:
    """Copy a character's performance clip onto the face in a shot's take."""
    aitools.locate("expression")
    with get_connection() as connection:
        shot = fetch(connection, "SELECT * FROM shots WHERE id = ?", job["target_id"])
        take = take_of(connection, shot["id"])
        driving = cast_file(connection, shot, "video",
                            "No character in this shot has a performance clip. Add one in Cast.")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        if aitools.has_gpu():
            program, device = ["inference.py"], []
        else:
            program = ["-c", NO_GPU_SCRIPT]
            device = ["--flag-force-cpu", "--no-flag-use-half-precision"]
        aitools.run("expression", [
            *program, "-s", str(take.resolve()), "-d", str(driving.resolve()),
            "-o", str(work), "--flag-crop-driving-video", *device,
        ], context.check_cancelled)
        results = [path for path in work.glob("*.mp4") if "_concat" not in path.name]
        keep(job, context, "shot", results[0] if results else work / "missing", "expression.mp4")


def clone_voice(job: dict, context) -> None:
    """Speak a dialogue line in the voice of the character's sample recording."""
    aitools.locate("voice")
    with get_connection() as connection:
        cue = fetch(connection, "SELECT * FROM audio_cues WHERE id = ?", job["target_id"])
        if cue["kind"] != "dialogue" or not cue["character_id"]:
            raise JobError("Only dialogue with a character as speaker can use a cloned voice")
        sample = media_store.latest(connection, "character", cue["character_id"], "audio")
    if sample is None:
        raise JobError("Add a voice sample to this character in Cast first")
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        text = work / "line.txt"
        text.write_text(cue["text"], encoding="utf-8")
        output = work / "cloned.wav"
        aitools.run("voice", [
            "-c", VOICE_SCRIPT, str(media_store.absolute_path(sample["path"]).resolve()),
            str(text), str(cue["speed"]), str(output), str(work),
        ], context.check_cancelled)
        keep(job, context, "cue", output, "cloned.wav")
