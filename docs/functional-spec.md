# ASMR Hub Functional Specification

## Product Goal

Build a local web control center for managing ASMR works by RJ metadata. The system should make it easy to discover resources, organize Baidu Netdisk files, download authorized resources, and translate Japanese ASMR audio while preserving dry-run-first safety.

## Non-Goals

- No bypassing login, payment, permissions, hidden content, archive passwords, DRM, or site access controls.
- No public hosting by default.
- No irreversible deletion. Local cleanup must use quarantine and rollback.
- No automatic station-coin spending without a per-action confirmation record.

## Work Center

Each RJ work should aggregate:

- DLsite metadata: title, maker/circle, release date, content type, tags, URL, cover.
- Local availability: download path, archive path, translated outputs.
- Baidu availability: remote path, fs_id, organized state.
- asmr.one candidates: work page, tracks, downloadable files when authorized.
- north-plus candidates: thread title, URL, visible resource links, login/payment requirements.

## Source Discovery

Supported source types:

- DLsite: authoritative metadata lookup by RJ/RE/VJ/BJ and title.
- asmr.one: work lookup, track listing, favourites sync, authorized download.
- north-plus fid-128: search, thread inspection, visible resource extraction, user-confirmed paid access.
- Baidu Netdisk: remote file matching and organization planning.
- Manual links: user-added URLs with source notes.

## Baidu Organization

Remote target format:

`/同人ASMR/{maker}/[date] [RJ] [maker] title.ext`

Rules:

- Planning is always dry-run.
- Execution requires explicit confirmation.
- Duplicate target paths are review items.
- Non-ASMR RJ works can be included when requested.
- Existing target paths are not overwritten unless a future force workflow is explicitly added.

## north-plus Workflow

1. User imports or refreshes browser login state.
2. Search fid-128 by RJ/title/maker.
3. Inspect thread with the user's visible permissions.
4. If a resource requires station coins, show cost and require explicit confirmation.
5. Store resource candidates with provenance.
6. Create a download task only after user acceptance.

## Translation Workflow

1. Select downloaded audio files for a work.
2. Create a WhisperX task.
3. Transcribe, optionally align/diarize, then translate.
4. Export TXT/SRT/VTT/JSON/TSV outputs.
5. Attach outputs to the RJ work record.
