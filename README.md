# ASMR Hub

Local-only ASMR resource control center for RJ metadata, Baidu Netdisk organization, resource discovery, downloads, and Japanese ASMR transcription/translation workflows.

## Scope

ASMR Hub coordinates existing local projects instead of replacing them:

- `F:\anime-backup-desktop`: DLsite metadata, Baidu Netdisk operations, local scan/organize/RAR packing.
- `F:\crawler_project`: asmr.one, AList, and north-plus resource discovery/download spiders.
- `F:\whisperx_pro_studio`: WhisperX transcription, translation, and subtitle/text exports.

The app is designed for localhost use only. High-risk actions remain explicit: remote move/rename, local quarantine, archive packing, and paid north-plus access require a user-confirmed execute step.

## Tech Stack

- Backend: Django + Django REST Framework
- Frontend: React + Vite + TypeScript
- Database: SQLite for the first version
- Workers: database-backed job records first, optional Celery/Redis later

## First Milestone

1. Configure paths for the three existing projects.
2. Query DLsite metadata by RJ through `anime-backup-desktop`.
3. Show a work detail page with DLsite, Baidu, asmr.one, and north-plus sections.
4. Generate and inspect Baidu `/同人ASMR` dry-run organization plans.
5. Run asmr.one lookup/download jobs through `crawler_project`.
6. Record all long-running work in a unified job log.

## Development

```powershell
cd F:\asmr_hub\backend
uv sync
uv run python manage.py migrate
uv run python manage.py runserver 127.0.0.1:8765

# in another terminal, keep queued jobs moving
uv run python manage.py run_worker

cd F:\asmr_hub\frontend
npm install
npm run dev
```
