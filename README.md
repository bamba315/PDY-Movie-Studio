# PDY Movie Studio

A self-hosted studio for producing animated films with open-source AI: screenplay,
scenes, shots, characters, locations, props, storyboards, image and video
generation, Blender renders and final assembly. No paid AI APIs.

## Continuing the work

Start from `origin/main`; every change to `apps/` pushed there is released as
the next `v0.1.x` desktop installer, and installed apps update themselves. The
desktop app is the only installer; do not add a second one.

- `apps/api` FastAPI backend, `apps/web` interface, `apps/desktop` Windows app
- AI tools are listed in `apps/desktop/ai-components.json` and installed by the
  app's **Studio > Set up AI tools** window (`apps/desktop/setup.js`)
- Lip sync, face identity, expression animation and voice cloning run as jobs
  (`apps/api/app/services/performance.py`), each tool in its own Python; the
  **Character tools** workflow installs and runs them on Windows

Timeline clips can be dragged to reorder them and trimmed from their right
edge, with undo. **Analyze beats** measures a music cue's tempo; **Check
quality** reports black frames and flicker in a take.

Not built yet:

- Cutting shots to the measured beat, dance and motion retargeting
- Facial microexpression and blink timing
- Checking every take automatically and re-rendering the failures
- Splitting a clip, trimming its start, moving it to another scene, redo
- Remote GPU worker queue and rented-GPU scheduling, spending and shutdown controls
- Resuming a generation part-way through
- Off-machine backup, user accounts
- A central license inventory

## Run it (Windows PowerShell)

Needs Python 3.14+, Node.js, and FFmpeg on PATH. Blender is optional.

Backend, from the repository root:

```powershell
cd apps\api
py -3.14 -m venv .venv          # first time only
.\.venv\Scripts\python.exe -m pip install -e ".[dev,analysis]"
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
| Images (model) | `models/diffusion_models` | `z_image_turbo_bf16.safetensors` |
| Images (text encoder) | `models/text_encoders` | `qwen_3_4b.safetensors` |
| Images (VAE) | `models/vae` | `ae.safetensors` |
| Video | `models/diffusion_models` | `wan2.2_ti2v_5B_fp16.safetensors` |
| Video text encoder | `models/text_encoders` | `umt5_xxl_fp8_e4m3fn_scaled.safetensors` |
| Video VAE | `models/vae` | `wan2.2_vae.safetensors` |

For consistent characters and sharper video, also add:

| Use | Folder | File |
| --- | --- | --- |
| Character-consistent storyboard images (FLUX.2 klein 4B, Apache 2.0) | `models/diffusion_models` | `flux-2-klein-4b-fp8.safetensors` |
| Its VAE | `models/vae` | `flux2-vae.safetensors` |
| Sharpen to 1080p (Real-ESRGAN) | `models/upscale_models` | `RealESRGAN_x2plus.pth` |

A storyboard image uses the reference pictures of up to three characters named
in the shot, so generate or upload character references first. Set
`CHARACTER_REFERENCES=false` to turn this off.

### Video with sound (LTX-2.5)

Choose **Video engine: LTX-2.5** for a production to get dialogue and ambient
sound generated with the picture. It needs a recent ComfyUI, a large graphics
card (the maker says 32 GB; compressed builds are reported to run in 16 GB) and:

| Folder | File |
| --- | --- |
| `models/diffusion_models` | `ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors` |
| `models/text_encoders` | `gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors` |
| `models/vae` | `ltx-2.5-video-vae-bf16.safetensors`, `ltx-2.5-audio-vae-bf16.safetensors` |
| `models/latent_upscale_models` | `ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors` |

Licence: LTX-2.x Community License, free for organisations under US$10M annual
revenue. Read it before you distribute films. A shot with two storyboard
pictures starts on the first and ends on the last.

### One prompt to a production

Install [Ollama](https://ollama.com), then run `ollama pull gemma4:12b`
(Apache 2.0). Type a film idea on the home page. The model writes characters,
locations, scenes, shots, storyboard prompts and dialogue, which you can edit
before generating anything. Use `OLLAMA_MODEL` to pick another model.

Images use Z-Image Turbo (Apache 2.0). Set `IMAGE_ENGINE=sdxl` to use `models/checkpoints/sd_xl_base_1.0.safetensors` instead.

Check each model's licence before using or distributing its output. Workflows are
ComfyUI API-format files in `apps/api/app/workflows`; edit them or set
`COMFYUI_WORKFLOW_DIR`.

A generated clip is at most 5 seconds (`VIDEO_MAX_SECONDS`), so split longer
shots. A shot's video starts from its first storyboard image when there is one.

## Audio

Add dialogue, sound effects and music in the **Audio** tab. Film assembly places
each one at its shot's start plus the offset you set.

| Sound | Model (licence) | Runs on |
|---|---|---|
| Dialogue | Kokoro 82M (Apache 2.0) | This PC's CPU |
| Music | ACE-Step 1.5 (MIT) | ComfyUI |
| Sound effects | Stable Audio 3 Medium (Stability AI Community License) | ComfyUI |

Stable Audio 3 is **not** an open-source licence: commercial use requires
registration with Stability AI and is limited to organisations under US$1M
annual revenue. Read it before releasing a film that uses its effects.

### Set up dialogue (about 350 MB, no GPU needed)

```powershell
cd apps\api
.\.venv\Scripts\python.exe -m pip install -e ".[dev,speech,analysis]"
New-Item -ItemType Directory -Force data\models
$release = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
curl.exe -L -o data\models\kokoro-v1.0.onnx "$release/kokoro-v1.0.onnx"
curl.exe -L -o data\models\voices-v1.0.bin "$release/voices-v1.0.bin"
```

Restart the API afterwards. Kokoro uses espeak-ng and phonemizer, which are
GPL-licensed; check this before distributing the app. Voices are preset (no
voice cloning) and offer limited emotional control.

### Music and effect model files

| ComfyUI folder | File |
|---|---|
| `models/diffusion_models` | `acestep_v1.5_turbo.safetensors` |
| `models/text_encoders` | `qwen_0.6b_ace15.safetensors`, `qwen_4b_ace15.safetensors` |
| `models/vae` | `ace_1.5_vae.safetensors` |
| `models/checkpoints` | `stable_audio_3_medium.safetensors` |
| `models/text_encoders` | `t5gemma_b_b_ul2.safetensors` |

## Film assembly

Shots are joined in scene and shot order. Audio on a shot starts with that shot;
audio on the project plays under the whole film.

## Data

The database and media are in `apps/api/data`. Back up that folder.

## Not built yet

- Deployment, GPU provisioning, scheduling, spending limits and shutdown
- Off-machine backup of outputs
- User accounts

## Desktop app (Windows)

Installer, automatic updates and releases: see [apps/desktop/README.md](apps/desktop/README.md).
The packaged app includes FFmpeg (GPL) and the espeak-ng speech library (GPL);
review those licences before giving the installer to anyone else.

## Setting up the AI tools

The desktop app opens **Set up AI tools** on first start (also under the Studio
menu). It downloads the speech voices, Ollama and its story model, ComfyUI and
the chosen models, with one progress bar, resuming interrupted downloads.
LTX-2.5 is licence-gated and needs your own Hugging Face token.

Press `?` in the editor for the guide and keyboard shortcuts.
