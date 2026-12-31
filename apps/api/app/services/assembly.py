"""Cut the finished shots into one film with FFmpeg.

Shot audio (dialogue, effects) starts where its shot starts. Audio attached
to the project is a music or ambience bed under the whole film.
"""

import shutil
import tempfile
from pathlib import Path

from app.core.config import get_settings
from app.services import media_store
from app.services.job_errors import JobError
from app.services.processes import run_tool
from app.services.project_database import get_connection

AUDIO_BATCH = 40


def collect_timeline(connection, project_id: str, allow_missing: bool):
    shots = connection.execute(
        """
        SELECT shots.*, scenes.scene_number FROM shots
        JOIN scenes ON scenes.id = shots.scene_id
        WHERE scenes.project_id = ?
        ORDER BY scenes.scene_number, shots.shot_number
        """,
        (project_id,),
    ).fetchall()

    timeline, missing = [], []
    for shot in shots:
        video = media_store.latest(connection, "shot", shot["id"], "video")
        if video is None:
            missing.append(f"scene {shot['scene_number']} shot {shot['shot_number']}")
            continue
        audio = connection.execute(
            "SELECT path FROM media WHERE owner_type = 'shot' AND owner_id = ? AND kind = 'audio'",
            (shot["id"],),
        ).fetchall()
        timeline.append((shot, video["path"], [row["path"] for row in audio], video["name"]))

    if missing and not allow_missing:
        shown = ", ".join(missing[:10])
        raise JobError(f"{len(missing)} shot(s) have no video: {shown}")
    if not timeline:
        raise JobError("There are no shot videos to assemble")
    return timeline


def generated_cues(project_id: str, starts: dict, talking: set = frozenset()):
    """Audio cues placed on the timeline. Cues on skipped shots are left out."""
    placed = []
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM audio_cues WHERE project_id = ? ORDER BY created_at", (project_id,)
        ).fetchall()
        for cue in rows:
            if cue["shot_id"] and cue["shot_id"] not in starts:
                continue
            if cue["kind"] == "dialogue" and cue["shot_id"] in talking:
                continue  # the clip already speaks this line
            audio = media_store.latest(connection, "cue", cue["id"], "audio")
            if audio:
                start = starts.get(cue["shot_id"], 0.0) + cue["start_offset"]
                placed.append(
                    (media_store.absolute_path(audio["path"]), start, cue["volume"])
                )
    return placed


def has_sound(path: Path, ffmpeg: str, check_cancelled) -> bool:
    ffprobe = str(Path(ffmpeg).with_name(Path(ffmpeg).name.replace("ffmpeg", "ffprobe")))
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "streams.txt"
        run_tool(
            [ffprobe, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
             "-of", "csv=p=0", "-o", str(report), str(path)],
            check_cancelled,
        )
        return bool(report.read_text().strip())


def media_seconds(path: Path, ffmpeg: str, check_cancelled) -> float:
    """Length of a normalised clip, from its frame count."""
    ffprobe = str(Path(ffmpeg).with_name(Path(ffmpeg).name.replace("ffmpeg", "ffprobe")))
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "duration.txt"
        run_tool(
            [ffprobe, "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", "-o", str(report), str(path)],
            check_cancelled,
        )
        return float(report.read_text().strip())


def mix(cues, seconds: float, target: Path, check_cancelled) -> None:
    """Mix (path, start time, volume) entries into one lossless track."""
    command = [get_settings().ffmpeg_path, "-y"]
    chains = []
    for index, (path, start, volume) in enumerate(cues):
        command += ["-i", str(path)]
        chains.append(
            f"[{index}:a]aformat=sample_rates=48000:channel_layouts=stereo,"
            f"volume={volume},adelay={round(start * 1000)}:all=1[a{index}]"
        )
    labels = "".join(f"[a{index}]" for index in range(len(cues)))
    chains.append(f"{labels}amix=inputs={len(cues)}:duration=longest:normalize=0[mix]")
    # Floating point keeps overlapping sounds from clipping between passes.
    command += ["-filter_complex", ";".join(chains), "-map", "[mix]",
                "-c:a", "wavpack", "-sample_fmt", "fltp", "-t", f"{seconds:.3f}", str(target)]
    run_tool(command, check_cancelled)


def add_soundtrack(video: Path, cues, seconds: float, work: Path, check_cancelled) -> Path:
    # Mix in batches: a feature film has more sounds than one command can name.
    level = 0
    while len(cues) > 1:
        mixed = []
        for index in range(0, len(cues), AUDIO_BATCH):
            target = work / f"mix_{level}_{index}.wv"
            mix(cues[index:index + AUDIO_BATCH], seconds, target, check_cancelled)
            mixed.append((target, 0.0, 1.0))
        cues, level = mixed, level + 1
    if level == 0:
        target = work / "mix_single.wv"
        mix(cues, seconds, target, check_cancelled)
        cues = [(target, 0.0, 1.0)]

    output = work / "film.mp4"
    run_tool(
        [get_settings().ffmpeg_path, "-y", "-i", str(video), "-i", str(cues[0][0]),
         "-map", "0:v", "-map", "1:a", "-af", "alimiter,apad", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-t", f"{seconds:.3f}", str(output)],
        check_cancelled,
    )
    return output


def assemble_film(job: dict, context) -> None:
    settings = get_settings()
    params = job["params"]
    width = params.get("width") or 1280
    height = params.get("height") or 704
    fps = settings.video_fps

    with get_connection() as connection:
        timeline = collect_timeline(connection, job["project_id"], params.get("allow_missing"))
        music = connection.execute(
            "SELECT path FROM media WHERE owner_type = 'project' AND owner_id = ? "
            "AND kind = 'audio' ORDER BY created_at",
            (job["project_id"],),
        ).fetchall()

    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        clips, cues, starts, elapsed = [], [], {}, 0.0
        talking = set()
        for index, (shot, video, audio, name) in enumerate(timeline):
            clip = work / f"clip_{index:05d}.mp4"
            filters = (
                f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},format=yuv420p"
            )
            limit = []
            if shot["duration_seconds"]:
                # Hold the last frame if the clip is shorter than planned.
                filters += f",tpad=stop_mode=clone:stop_duration={shot['duration_seconds']}"
                limit = ["-t", str(shot["duration_seconds"])]
            run_tool(
                [settings.ffmpeg_path, "-y", "-i", str(media_store.absolute_path(video)),
                 "-an", "-vf", filters, "-c:v", "libx264", "-preset", "medium",
                 "-crf", "18", *limit, str(clip)],
                context.check_cancelled,
            )
            starts[shot["id"]] = elapsed
            cues += [(media_store.absolute_path(path), elapsed, 1.0) for path in audio]
            length = media_seconds(clip, settings.ffmpeg_path, context.check_cancelled)
            source = media_store.absolute_path(video)
            if has_sound(source, settings.ffmpeg_path, context.check_cancelled):
                sound = work / f"sound_{index:05d}.wav"
                run_tool(
                    [settings.ffmpeg_path, "-y", "-i", str(source), "-vn", "-t", f"{length:.3f}",
                     str(sound)],
                    context.check_cancelled,
                )
                cues.append((sound, elapsed, 1.0))
            if "ltxtalk" in name:
                talking.add(shot["id"])
            elapsed += length
            clips.append(clip)
            context.progress(0.8 * (index + 1) / len(timeline))

        listing = work / "clips.txt"
        listing.write_text("".join(f"file '{clip.name}'\n" for clip in clips), encoding="utf-8")
        silent = work / "silent.mp4"
        run_tool(
            [settings.ffmpeg_path, "-y", "-f", "concat", "-safe", "0", "-i", listing.name,
             "-c", "copy", silent.name],
            context.check_cancelled,
            cwd=work,
        )

        cues += [(media_store.absolute_path(row["path"]), 0.0, 1.0) for row in music]
        cues += generated_cues(job["project_id"], starts, talking)
        # A sound placed after the last frame would never be heard.
        cues = [cue for cue in cues if cue[1] < elapsed]
        output = silent
        if cues:
            output = add_soundtrack(silent, cues, elapsed, work, context.check_cancelled)

        relative = media_store.new_relative_path(job["project_id"], "film.mp4")
        shutil.move(output, media_store.absolute_path(relative))

    media_store.register(
        job["project_id"], "project", job["project_id"], relative, "film.mp4", job["id"]
    )
