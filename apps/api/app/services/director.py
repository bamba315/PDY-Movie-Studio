import json
import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings

SYSTEM_PROMPT = """You are a movie director. Convert the user request into a JSON movie plan.
Return JSON only with this exact shape:
{
  "title": "string",
  "genre": "string",
  "logline": "string",
  "characters": [{"name":"string","role":"string","appearance":"string","voice":"string","emotion_style":"string"}],
  "scenes": [{"scene_number":1,"location":"string","time":"string","summary":"string","music_mood":"string","shots":[{"shot_number":1,"camera":"string","action":"string","dialogue":"string","emotion":"string","duration_seconds":5,"music_cue":"string","continuity":"string"}]}]
}
Use only details supported by the request. Do not invent copyrighted songs. Music cues must describe mood or beat, not a named copyrighted track."""

RUNNER = """import json,sys
from llama_cpp import Llama
model_path=sys.argv[1]
request=sys.stdin.read()
llm=Llama(model_path=model_path,n_ctx=4096,n_gpu_layers=0,verbose=False)
messages=[{"role":"system","content":sys.argv[2]},{"role":"user","content":request}]
result=llm.create_chat_completion(messages=messages,max_tokens=2500,temperature=.2,response_format={"type":"json_object"})
print(result["choices"][0]["message"]["content"])
"""


def _download_model(python_exe: str, model_dir: Path) -> None:
    model_dir.mkdir(parents=True, exist_ok=True)
    command = [
        python_exe,
        "-m",
        "huggingface_hub.commands.huggingface_cli",
        "download",
        "Qwen/Qwen2.5-3B-Instruct-GGUF",
        "qwen2.5-3b-instruct-q4_k_m.gguf",
        "--local-dir",
        str(model_dir),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def create_movie_plan(request: str) -> dict:
    settings = get_settings()
    python_exe = settings.director_python_exe or sys.executable
    model_dir = Path(
        settings.director_model_dir
        or (settings.data_dir / "models" / "director")
    )
    model_path = model_dir / "qwen2.5-3b-instruct-q4_k_m.gguf"
    if not model_path.exists():
        _download_model(python_exe, model_dir)
    if not model_path.exists():
        raise RuntimeError("Director model download completed without the GGUF file.")

    result = subprocess.run(
        [python_exe, "-c", RUNNER, str(model_path), SYSTEM_PROMPT],
        input=request,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    try:
        return json.loads(result.stdout.strip())
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Director returned invalid JSON: {result.stdout[:500]}") from exc
