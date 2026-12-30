"""Generate the sound for one audio cue: speech, music or a sound effect."""

from app.core.config import get_settings
from app.services import media_store, speech
from app.services.generation import fetch, run_comfy, settle_seed
from app.services.project_database import get_connection

DEFAULT_SECONDS = {"music": 60.0, "sfx": 5.0}


def generate_cue_audio(job: dict, context) -> None:
    with get_connection() as connection:
        cue = fetch(connection, "SELECT * FROM audio_cues WHERE id = ?", job["target_id"])
        voice = cue["voice"]
        if not voice and cue["character_id"]:
            voice = fetch(
                connection, "SELECT voice FROM characters WHERE id = ?", cue["character_id"]
            )["voice"]

    if cue["kind"] == "dialogue":
        relative = media_store.new_relative_path(job["project_id"], "line.wav")
        speech.synthesize(
            cue["text"], voice or get_settings().default_voice, cue["speed"],
            media_store.absolute_path(relative),
        )
        context.check_cancelled()
        media_store.register(
            job["project_id"], "cue", job["target_id"], relative, "dialogue.wav", job["id"]
        )
        return

    settings = get_settings()
    values = {
        "prompt": cue["text"],
        "seconds": cue["seconds"] or DEFAULT_SECONDS[cue["kind"]],
        "seed": settle_seed(job),
    }
    if cue["kind"] == "music":
        values |= {
            "lyrics": cue["lyrics"] or "[instrumental]",
            "bpm": cue["bpm"] or 100,
            "music_model": settings.comfyui_music_model,
            "text_encoder_1": settings.comfyui_music_text_encoder_1,
            "text_encoder_2": settings.comfyui_music_text_encoder_2,
            "vae": settings.comfyui_music_vae,
        }
    else:
        values |= {
            "checkpoint": settings.comfyui_sfx_checkpoint,
            "text_encoder": settings.comfyui_sfx_text_encoder,
        }
    run_comfy(job, cue["kind"], values, None, "audio", "cue", context)
