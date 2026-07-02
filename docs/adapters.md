# Adapter Design

## AnimeBackupAdapter

Wraps `F:\anime-backup-desktop` CLI commands.

Required methods:

- `health()`
- `baidu_status()`
- `dlsite_lookup(product_id)`
- `baidu_scan(root, limit=None)`
- `remote_asmr_plan(listing, output_dir, include_non_asmr=False, workers=20)`
- `remote_asmr_apply(plan_path, output_dir, execute=False, limit=None)`
- `local_scan(root)`

Execution rules:

- Always request JSON output when available.
- Set `PYTHONIOENCODING=utf-8` on Windows.
- Never pass `--execute` unless the caller has an audit confirmation.

## CrawlerProjectAdapter

Wraps `F:\crawler_project` Scrapy commands.

Required methods:

- `asmr_one_lookup(product_id)`
- `asmr_one_download(product_id, output_dir, format="all")`
- `asmr_one_sync_favourites()`
- `north_plus_search(query, max_pages=3)`
- `north_plus_inspect_thread(url)`
- `north_plus_download(url, output_dir, authorization_id)`

Execution rules:

- Spider outputs must be written to deterministic JSON files.
- Downloads must produce a manifest.
- north-plus paid access requires an authorization record.

## WhisperXAdapter

Wraps a future headless CLI from `F:\whisperx_pro_studio`.

Required methods:

- `health()`
- `transcribe_translate(input_path, output_dir, language="ja", translate_to="zh")`
- `read_outputs(output_dir)`

Interim behavior:

- Until a headless CLI exists, ASMR Hub can create a translation task manifest for manual processing in WhisperX Pro Studio.
