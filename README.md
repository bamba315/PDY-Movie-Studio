# PDY Movie Studio

A self-hosted AI-powered movie production studio.

## Project goals

- AI-assisted screenplay and story development
- Character design and consistency
- Storyboard and shot planning
- AI image and video generation
- 3D animation and rendering
- Voice and audio production
- Movie editing and assembly
- GPU resource management
- Scheduled Vast.ai GPU workers

## Architecture

- Frontend: Next.js
- Backend: Python FastAPI
- Database: To be selected
- Job orchestration: Redis/Celery, subject to implementation review
- AI generation: ComfyUI and compatible open-source models
- 3D production: Blender
- Video processing: FFmpeg
- GPU provider: Vast.ai

## Development principles

- No paid AI inference APIs.
- Use genuine open-source projects and model weights.
- No fake production data.
- No hardcoded credentials or API secrets.
- Preserve third-party licences and attribution.
- Keep production assets independent of temporary GPU workers.

## Repository structure

- `apps/web`: Studio frontend
- `apps/api`: Application backend
- `services/gpu-worker`: Remote GPU execution service
- `services/media-engine`: Media processing
- `orchestration`: Production workflow coordination
- `shared`: Shared application contracts
- `infra`: Deployment and infrastructure configuration
- `docs`: Technical documentation
- `tests`: Automated tests
- `third_party`: External source integrations

## Status

Initial project structure created. Implementation has not yet begun.
