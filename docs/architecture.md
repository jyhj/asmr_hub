# ASMR Hub Architecture

## System Shape

ASMR Hub is a local Django API plus a React frontend. It orchestrates existing projects through adapters and records all activity in its own SQLite database.

```text
React UI -> Django REST API -> Adapters -> Existing projects
                         |-> SQLite state and audit log
```

## Existing Project Boundaries

`anime-backup-desktop` remains responsible for DLsite metadata lookup, Baidu OAuth/list/move/rename, remote ASMR planning/apply, local scan, organization, RAR packing, and quarantine/rollback.

`crawler_project` remains responsible for Scrapy/Playwright crawling, asmr.one lookup/download, and north-plus search/thread/resource extraction.

`whisperx_pro_studio` remains responsible for WhisperX transcription, translation, and subtitle/text exports.

## Adapter Strategy

Phase 1 uses subprocess calls with JSON outputs. This avoids importing Scrapy and WhisperX into the Django process.

Phase 2 can promote stable commands into package APIs if command execution becomes a bottleneck.

## Job Execution

Long-running operations are represented as `Job` records. A worker process can pick queued jobs and update status/progress/logs.

Initial implementation can execute short jobs synchronously and use management commands for long operations. Celery/Redis can be added later without changing the UI contract.

## Localhost Security

- Bind backend to `127.0.0.1` by default.
- Do not store raw passwords in the database.
- Browser login states live under `data/browser_state` and are ignored by git.
- High-risk operations create `AuditEvent` records.
- Redact tokens/cookies from logs and command records.
