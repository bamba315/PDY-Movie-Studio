# PDY Movie Studio

A self-hosted studio for producing animated films with open-source AI: screenplay,
scenes, shots, characters, locations, props, storyboards, image and video
generation, Blender renders and final assembly. No paid AI APIs.

## Agent continuation path

The `v0.1.12` release is the current source baseline. Its tag points to commit
`06587e6cc5fc19af4eb72d834f434ef5693d613c`, which is also `origin/main`.

For a fresh clone:

```powershell
git clone https://github.com/bamba315/PDY-Movie-Studio.git
cd PDY-Movie-Studio
git fetch origin --tags
git switch -c feature/v0.1.12-recovery origin/main
git pull --ff-only origin main
git rev-parse HEAD
```

The last command must print
`06587e6cc5fc19af4eb72d834f434ef5693d613c` for the exact release source.

For an existing workspace that already has the old `fix/deletion-cleanup`
branch and old untracked `installer/` or `third_party/` folders:

```powershell
git fetch origin --tags
git switch -c feature/v0.1.12-recovery origin/main
git pull --ff-only origin main
git status
```

Do not run `git submodule update` on this release source. The `v0.1.12`
main source removed the old third-party submodule layout. Old untracked
`installer/` or `third_party/` folders from the older branch are not part of
the release source. A fresh clone is safest; do not commit or delete old
untracked third-party worktrees without reviewing them.

The release installer asset is:

```text
https://github.com/bamba315/PDY-Movie-Studio/releases/download/v0.1.12/PDY-Movie-Studio-Setup-0.1.12.exe
```

The asset exists and is 271,953,398 bytes. Its release SHA256 is
`3cc8a3c72409127b5c58f28fc6f7ee6f54ae717dfc04b574697c42bc3b45f28a`.
The asset URL was checked, but a clean-device installer runtime was not
verified from this source path.

## Current release gaps

The `v0.1.12` source already includes:

- One prompt to a production
- Script/bible/scene/shot generation
- Character/location/asset records
- Character-consistent storyboard images
- Persistent database jobs
- Retry/cancel/job history
- ComfyUI image/video generation
- LTX-2.5 video with dialogue and ambience
- Kokoro local dialogue
- ACE-Step music
- Stable Audio effects
- FFmpeg film assembly
- Blender render jobs
- Professional studio/timeline interface
- Electron Windows desktop app
- Automatic update checks
- AI tools setup
- FFmpeg bundled in the desktop package

Still missing or incomplete:

- Lip sync
- Voice cloning
- Exact beat-to-action/camera synchronization
- Exact dance/motion retargeting
- Exact facial microexpression/blink timing
- Automatic quality validation and rerender loop
- Automatic identity/lip-sync/voice/expressions for every shot
- Commercial copyrighted-song search/download
- Full user-owned/licensed music upload workflow in the UI
- Remote GPU worker queue/Vast.ai scheduling
- True generation checkpoint resume
- Deployment/spending/shutdown controls
- Off-machine backup
- User accounts
- Central license inventory
- Installer erase-existing-data choice
- Existing package detection in the old Inno installer path
- Hidden launcher shortcut for the old Inno installer path

The old Inno installer files under `installer/` are not the `v0.1.12` release
source. `v0.1.12` uses `apps/desktop` Electron/NSIS packaging. Other agents
must continue from `origin/main`/`v0.1.12`, not the older
`fix/deletion-cleanup` Inno installer branch.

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
.\.venv\Scripts\python.exe -m pip install -e ".[dev,speech]"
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

- Lip sync and voice cloning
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
