# Desktop app

The installer holds the web interface, the backend, FFmpeg and the speech engine.
ComfyUI, its models and Blender are installed separately.

## Releases

A push to `main` that changes `apps/` runs the tests on Windows, builds
`PDY-Movie-Studio-Setup-<version>.exe` and publishes it under GitHub Releases.
Installed apps check at start-up and every 30 minutes. An update installs on
restart and the app never offers one while jobs are queued or running.

## First install

1. Download the newest Setup file from the repository's Releases page and run it.
   It is not code-signed, so Windows shows a warning: **More info > Run anyway**.
2. When asked, paste a fine-grained GitHub token limited to this repository with
   **Contents: Read-only**. Renew it before it expires.
3. **Studio > Download speech model** for dialogue.
4. For images, video and music, unpack ComfyUI's Windows portable build, add the
   models listed in the main README, then **Studio > Choose ComfyUI folder**.
5. For Blender renders, create a `.env` file in the data folder
   (**Studio > Open data folder**) containing `BLENDER_PATH=C:/.../blender.exe`.

Films, the database and settings are in `%APPDATA%\PDY Movie Studio`. Updates and
uninstalling leave them in place. Back that folder up.
