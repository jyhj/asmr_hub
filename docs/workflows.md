# Workflows

## RJ Lookup

1. User searches `RJ01234567`.
2. ASMR Hub normalizes the product ID.
3. `AnimeBackupAdapter.dlsite_lookup()` fetches metadata.
4. A `Work` record is created or refreshed.
5. Source discovery buttons become available.

## Source Discovery

1. User requests asmr.one or north-plus search.
2. A `Job` is created.
3. `CrawlerProjectAdapter` runs the matching spider.
4. Output JSON is imported as `SourceCandidate` rows.
5. The work detail page shows candidates ranked by confidence.

## Download

1. User accepts a source candidate.
2. A `DownloadTask` is created.
3. For paid north-plus content, an `AuditEvent` confirmation is required first.
4. The crawler downloads into a configured staging directory.
5. A manifest is attached to the task.
6. The downloaded path can be scanned by `anime-backup-desktop`.

## Baidu Remote Organization

1. User scans or imports a Baidu listing.
2. ASMR Hub calls `remote-asmr-plan` without execute.
3. Plan rows are imported for review.
4. User resolves conflicts and confirms execution.
5. ASMR Hub calls `remote-asmr-apply --execute` only after confirmation.
6. Apply results are stored and shown on the plan page.

## Translation

1. User selects downloaded audio files.
2. A `TranslationTask` is created.
3. ASMR Hub calls WhisperX headless CLI when available.
4. Output files are attached to the work.
5. Failed tasks can be retried with updated settings.
