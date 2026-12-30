# PDY Movie Studio

A self-hosted studio for producing animated films with open-source AI: screenplay,
scenes, shots, characters, locations, props, storyboards, image and video
generation, Blender renders and final assembly. No paid AI APIs.

## Run it (Windows PowerShell)

Needs Python 3.14+, Node.js, and FFmpeg on PATH. Blender is optional.

Backend, from the repository root:

```powershell
cd apps\api
py -3.14 -m venv .venv          # first time only
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env     # first time only
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Frontend, in a second PowerShell window:

```powershell
cd apps\web
npm install
npm run dev
```

Open http://localhost:3000. Tests: `.\.venv\Scripts\python.exe -m pytest -q` in `apps\api`.

The API has no login. Keep it on your own machine.

## Generation

Jobs are stored in the database and run one at a time by a worker inside the API
process, so run a single API process. Point `COMFYUI_BASE_URL` at a ComfyUI
server on a GPU machine. Do not install models on a PC without a suitable GPU.

| Use | ComfyUI folder | Default file (set in `.env`) |
|---|---|---|
| Images | `models/checkpoints` | `sd_xl_base_1.0.safetensors` |
| Video | `models/diffusion_models` | `wan2.2_ti2v_5B_fp16.safetensors` |
| Video text encoder | `models/text_encoders` | `umt5_xxl_fp8_e4m3fn_scaled.safetensors` |
| Video VAE | `models/vae` | `wan2.2_vae.safetensors` |

Check each model's licence before using or distributing its output. Workflows are
ComfyUI API-format files in `apps/api/app/workflows`; edit them or set
`COMFYUI_WORKFLOW_DIR`.

A generated clip is at most 5 seconds (`VIDEO_MAX_SECONDS`), so split longer
shots. A shot's video starts from its first storyboard image when there is one.

## Film assembly

Shots are joined in scene and shot order. Audio on a shot starts with that shot;
audio on the project plays under the whole film.

## Data

The database and media are in `apps/api/data`. Back up that folder.

## Not built yet

- AI generation of dialogue, sound effects and music (upload audio instead)
- Deployment, GPU provisioning, scheduling, spending limits and shutdown
- Off-machine backup of outputs
- User accounts
