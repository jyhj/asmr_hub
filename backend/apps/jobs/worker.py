from __future__ import annotations

import traceback
import hashlib
import json
from pathlib import Path
from typing import Any

from django.conf import settings
from django.utils import timezone

from apps.adapters.anime_backup import AnimeBackupAdapter
from apps.adapters.crawler_project import CrawlerProjectAdapter
from apps.adapters.whisperx import WhisperXAdapter
from apps.audit.models import AuditEvent
from apps.baidu.models import OrganizePlan
from apps.baidu.services import import_apply_results, import_remote_plan
from apps.downloads.models import DownloadFile, DownloadTask
from apps.jobs.models import Job
from apps.settings_app.views import get_hub_settings
from apps.sources.models import SourceCandidate
from apps.translations.models import TranslationTask
from apps.works.models import Work


def run_next_job() -> Job | None:
    job = Job.objects.filter(status="queued").order_by("created_at").first()
    if job is None:
        return None
    run_job(job)
    return job


def run_job(job: Job) -> None:
    log_path = _job_log_path(job)
    job.status = "running"
    job.started_at = timezone.now()
    job.log_path = str(log_path)
    job.progress = 0.0
    job.save(update_fields=["status", "started_at", "log_path", "progress"])
    try:
        _append_log(log_path, f"Start job #{job.id}: {job.job_type}")
        result = _dispatch_job(job, log_path)
        job.status = "succeeded"
        job.result_json = result
        job.progress = 1.0
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "result_json", "progress", "finished_at"])
        _append_log(log_path, "Job succeeded")
        _after_job_succeeded(job)
    except Exception as exc:
        job.status = "failed"
        job.error = str(exc)
        job.finished_at = timezone.now()
        job.save(update_fields=["status", "error", "finished_at"])
        _append_log(log_path, "Job failed")
        _append_log(log_path, traceback.format_exc())


def _dispatch_job(job: Job, log_path: Path) -> dict[str, Any]:
    params = job.params_json or {}
    current = get_hub_settings()
    if job.job_type == "health_check":
        return {"status": "ok", "checked_at": timezone.now().isoformat()}
    if job.job_type == "project_health":
        return {
            "anime_backup": AnimeBackupAdapter(current.get("anime_backup_root")).health(),
            "crawler_project": CrawlerProjectAdapter(current.get("crawler_project_root")).health(),
            "whisperx": WhisperXAdapter(current.get("whisperx_project_root")).health(),
        }
    if job.job_type == "pipeline_template":
        return _expand_pipeline_template(job)
    if job.job_type == "pipeline_resume_work":
        work_id = int(params.get("work_id") or 0)
        if not work_id:
            raise ValueError("work_id is required")
        return _resume_work_pipeline(job, work_id)
    if job.job_type == "dlsite_lookup":
        product_id = str(params.get("product_id") or "").strip()
        if not product_id:
            raise ValueError("product_id is required")
        _append_log(log_path, f"Lookup DLsite metadata: {product_id}")
        result = AnimeBackupAdapter(current.get("anime_backup_root")).dlsite_lookup(product_id)
        _update_work_from_dlsite(params, product_id, result)
        return result
    if job.job_type == "baidu_remote_plan":
        output_dir = settings.DATA_DIR / "baidu" / "plans" / f"job-{job.id}"
        listing = str(params.get("listing") or "").strip() or None
        remote_root = str(params.get("remote_root") or current.get("default_remote_root") or "/同人ASMR")
        workers = int(params.get("workers") or 20)
        limit = params.get("limit")
        _append_log(log_path, f"Create Baidu remote ASMR plan: {remote_root}")
        result = AnimeBackupAdapter(current.get("anime_backup_root")).remote_asmr_plan(
            listing=listing,
            output_dir=str(output_dir),
            remote_root=remote_root,
            include_non_asmr=bool(params.get("include_non_asmr")),
            limit=int(limit) if limit is not None else None,
            workers=workers,
        )
        plan = import_remote_plan(result)
        return {**result, "plan_id": plan.id, "imported_items": plan.items.count()}
    if job.job_type == "baidu_remote_apply":
        plan_id = int(params.get("plan_id") or 0)
        plan_path = str(params.get("plan_path") or "").strip()
        if not plan_id or not plan_path:
            raise ValueError("plan_id and plan_path are required")
        output_dir = settings.DATA_DIR / "baidu" / "apply" / f"job-{job.id}"
        execute = bool(params.get("execute"))
        limit = params.get("limit")
        _append_log(log_path, f"Apply Baidu remote ASMR plan #{plan_id}: execute={execute}")
        result = AnimeBackupAdapter(current.get("anime_backup_root")).remote_asmr_apply(
            plan_path=plan_path,
            output_dir=str(output_dir),
            execute=execute,
            limit=int(limit) if limit is not None else None,
        )
        _finalize_baidu_apply(params, result)
        return result
    if job.job_type == "asmr_one_search":
        query = str(params.get("query") or params.get("product_id") or "").strip()
        if not query:
            raise ValueError("query is required")
        _append_log(log_path, f"Search asmr.one: {query}")
        result = CrawlerProjectAdapter(current.get("crawler_project_root")).asmr_one_lookup(query)
        _upsert_source_candidate(job, result)
        return result
    if job.job_type == "asmr_one_manifest":
        product_id = str(params.get("product_id") or "").strip()
        download_task_id = params.get("download_task_id")
        if not product_id or not download_task_id:
            raise ValueError("product_id and download_task_id are required")
        _append_log(log_path, f"Build asmr.one manifest: {product_id}")
        result = CrawlerProjectAdapter(current.get("crawler_project_root")).asmr_one_manifest(product_id)
        _update_download_task_manifest(int(download_task_id), result)
        return result
    if job.job_type == "asmr_one_download":
        download_task_id = params.get("download_task_id")
        if not download_task_id:
            raise ValueError("download_task_id is required")
        task = DownloadTask.objects.filter(pk=download_task_id).first()
        if task is None:
            raise ValueError("download task not found")
        limit = params.get("limit")
        _append_log(log_path, f"Download asmr.one manifest task #{task.id}")
        result = _run_asmr_one_download(task, current, int(limit) if limit is not None else None)
        return result
    if job.job_type == "download_local_scan":
        download_task_id = params.get("download_task_id")
        scan_root = str(params.get("scan_root") or "").strip()
        if not download_task_id or not scan_root:
            raise ValueError("download_task_id and scan_root are required")
        task = DownloadTask.objects.filter(pk=download_task_id).first()
        if task is None:
            raise ValueError("download task not found")
        _append_log(log_path, f"Scan local download files task #{task.id}: {scan_root}")
        return _scan_download_local_files(task, scan_root, compute_hash=bool(params.get("compute_hash")))
    if job.job_type == "whisperx_transcribe":
        translation_task_id = params.get("translation_task_id")
        if not translation_task_id:
            raise ValueError("translation_task_id is required")
        task = TranslationTask.objects.filter(pk=translation_task_id).first()
        if task is None:
            raise ValueError("translation task not found")
        _append_log(log_path, f"Run WhisperX translation task #{task.id}: {task.input_path}")
        return _run_whisperx_task(task, current)
    if job.job_type == "north_plus_search":
        query = str(params.get("query") or params.get("product_id") or "").strip()
        if not query:
            raise ValueError("query is required")
        _append_log(log_path, f"Search north-plus: {query}")
        cookie_file = str(current.get("north_plus_browser_state") or "").strip() or None
        result = CrawlerProjectAdapter(current.get("crawler_project_root")).north_plus_search(query, cookie_file=cookie_file)
        _upsert_source_candidate(job, result)
        return result
    if job.job_type == "north_plus_thread":
        url = str(params.get("url") or "").strip()
        source_candidate_id = params.get("source_candidate_id")
        if not url or not source_candidate_id:
            raise ValueError("url and source_candidate_id are required")
        _append_log(log_path, f"Inspect north-plus thread: {url}")
        cookie_file = str(current.get("north_plus_browser_state") or "").strip() or None
        result = CrawlerProjectAdapter(current.get("crawler_project_root")).north_plus_thread(url, cookie_file=cookie_file)
        _update_source_candidate_from_thread(int(source_candidate_id), result)
        return result
    raise ValueError(f"Unsupported job_type: {job.job_type}")


def _after_job_succeeded(job: Job) -> None:
    parent = job.parent
    if parent is None or parent.job_type != "pipeline_template":
        return
    if job.job_type == "pipeline_resume_work":
        _refresh_pipeline_parent_summary(parent)
        return
    work_id = _job_work_id(job)
    if not work_id:
        _refresh_pipeline_parent_summary(parent)
        return
    exists = Job.objects.filter(
        parent=parent,
        job_type="pipeline_resume_work",
        status__in={"queued", "running"},
        params_json__work_id=work_id,
    ).exists()
    if not exists:
        Job.objects.create(parent=parent, job_type="pipeline_resume_work", params_json={"work_id": work_id, "trigger_job_id": job.id})
    _refresh_pipeline_parent_summary(parent)


def _job_work_id(job: Job) -> int | None:
    params = job.params_json or {}
    raw_work_id = params.get("work_id")
    if raw_work_id:
        try:
            return int(raw_work_id)
        except (TypeError, ValueError):
            return None
    if job.job_type in {"asmr_one_manifest", "asmr_one_download", "download_local_scan"}:
        download_task_id = params.get("download_task_id")
        task = DownloadTask.objects.filter(pk=download_task_id).first()
        return task.work_id if task else None
    if job.job_type == "whisperx_transcribe":
        task = TranslationTask.objects.filter(pk=params.get("translation_task_id")).first()
        return task.work_id if task else None
    return None


def _refresh_pipeline_parent_summary(parent: Job) -> None:
    children = list(Job.objects.filter(parent=parent))
    summary: dict[str, int] = {}
    for child in children:
        summary[child.status] = summary.get(child.status, 0) + 1
    parent.result_json = {**parent.result_json, "child_summary": summary, "child_count": len(children)}
    parent.save(update_fields=["result_json"])


def _expand_pipeline_template(job: Job) -> dict[str, Any]:
    params = job.params_json or {}
    template = str(params.get("template") or "full_work_discovery")
    product_ids = _pipeline_product_ids(params)
    work_ids = [int(value) for value in params.get("work_ids", []) if str(value).isdigit()] if isinstance(params.get("work_ids"), list) else []
    for work_id in work_ids:
        work = Work.objects.filter(pk=work_id).first()
        if work and work.product_id not in product_ids:
            product_ids.append(work.product_id)
    created: list[int] = []
    for product_id in product_ids:
        work, _created = Work.objects.get_or_create(product_id=product_id, defaults={"product_type": product_id[:2], "title": product_id})
        if params.get("lookup_metadata", True):
            created.append(Job.objects.create(parent=job, job_type="dlsite_lookup", params_json={"product_id": product_id, "work_id": work.id}).id)
        if params.get("search_asmr_one", True):
            created.append(Job.objects.create(parent=job, job_type="asmr_one_search", params_json={"source": "asmr_one", "query": product_id, "work_id": work.id, "product_id": product_id}).id)
        if params.get("search_north_plus", True):
            created.append(Job.objects.create(parent=job, job_type="north_plus_search", params_json={"source": "north_plus", "query": product_id, "work_id": work.id, "product_id": product_id}).id)
        created.append(Job.objects.create(parent=job, job_type="pipeline_resume_work", params_json={"work_id": work.id}).id)
    return {"status": "expanded", "template": template, "product_ids": product_ids, "child_job_ids": created}


def _pipeline_product_ids(params: dict[str, Any]) -> list[str]:
    import re

    seen: set[str] = set()
    result: list[str] = []
    values = params.get("product_ids") if isinstance(params.get("product_ids"), list) else []
    text = "\n".join(str(value) for value in values) + "\n" + str(params.get("text") or "")
    for match in re.finditer(r"\b(RJ|RE|VJ|BJ)\s*[-_ ]?\s*(\d{6,10})\b", text, re.I):
        product_id = f"{match.group(1).upper()}{match.group(2)}"
        if product_id not in seen:
            seen.add(product_id)
            result.append(product_id)
    return result


def _resume_work_pipeline(job: Job, work_id: int) -> dict[str, Any]:
    work = Work.objects.filter(pk=work_id).first()
    if work is None:
        raise ValueError("work not found")
    created: list[int] = []
    asmr_sources = SourceCandidate.objects.filter(work=work, source="asmr.one")[:20]
    existing_manifest_source_ids = set(
        DownloadTask.objects.filter(work=work, source="asmr.one").values_list("source_candidate_id", flat=True)
    )
    for source in asmr_sources:
        if source.id in existing_manifest_source_ids:
            continue
        task = DownloadTask.objects.create(
            work=work,
            source_candidate=source,
            source=source.source,
            url=source.url,
            status="manifest_queued",
        )
        created.append(
            Job.objects.create(
                parent=job.parent or job,
                job_type="asmr_one_manifest",
                params_json={"download_task_id": task.id, "source_candidate_id": source.id, "product_id": work.product_id},
            ).id
        )

    for download_task in DownloadTask.objects.filter(work=work).exclude(target_path="")[:20]:
        if download_task.status in {"downloaded", "download_review", "local_scan_missing"}:
            created.append(
                Job.objects.create(
                    parent=job.parent or job,
                    job_type="download_local_scan",
                    params_json={"download_task_id": download_task.id, "scan_root": download_task.target_path or download_task.target_dir},
                ).id
            )

    audio_suffixes = {".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".aac"}
    existing_translation_inputs = set(TranslationTask.objects.filter(work=work).values_list("input_path", flat=True))
    for file_row in DownloadFile.objects.filter(work=work, status="local_found").exclude(target_path="")[:50]:
        if Path(file_row.target_path).suffix.lower() not in audio_suffixes or file_row.target_path in existing_translation_inputs:
            continue
        output_dir = settings.DATA_DIR / "translations" / f"work-{work.id}" / f"file-{file_row.id}"
        translation = TranslationTask.objects.create(
            work=work,
            input_path=file_row.target_path,
            status="queued",
            output_dir=str(output_dir),
            language="ja",
            translate_to="zh",
            settings_json={"formats": ["txt", "srt", "json"], "dry_run": True, "download_file_id": file_row.id},
        )
        created.append(Job.objects.create(parent=job.parent or job, job_type="whisperx_transcribe", params_json={"translation_task_id": translation.id}).id)
    return {"status": "resumed", "work_id": work.id, "created_child_job_ids": created}


def _finalize_baidu_apply(params: dict[str, Any], result: dict[str, Any]) -> None:
    plan = OrganizePlan.objects.filter(pk=params.get("plan_id")).first()
    imported_results = 0
    if plan is not None:
        imported_results = import_apply_results(plan, result)
        plan.status = "executed" if result.get("execute") else "dry_run_applied"
        if result.get("execute"):
            plan.executed_at = timezone.now()
        plan.summary_json = {**plan.summary_json, "last_apply": {**result, "imported_results": imported_results}}
        plan.save(update_fields=["status", "executed_at", "summary_json"])
    audit_id = params.get("audit_id")
    if audit_id:
        AuditEvent.objects.filter(pk=audit_id).update(result_json=result)


def _update_work_from_dlsite(params: dict[str, Any], product_id: str, result: dict[str, Any]) -> None:
    payload = result.get("result") if isinstance(result.get("result"), dict) else result
    if not isinstance(payload, dict):
        return
    work = Work.objects.filter(pk=params.get("work_id")).first() or Work.objects.filter(product_id=product_id).first()
    if work is None:
        return
    work.product_type = product_id[:2]
    work.title = str(payload.get("title") or work.title or product_id)
    work.original_title = str(payload.get("original_title") or work.original_title or "")
    work.maker = str(payload.get("maker") or work.maker or "")
    work.release_date = payload.get("release_date") or work.release_date
    work.content_type = str(payload.get("content_type_hint") or work.content_type or "")
    work.dlsite_url = str(payload.get("url") or work.dlsite_url or "")
    work.metadata_json = payload
    work.last_refreshed_at = timezone.now()
    work.save(
        update_fields=[
            "product_type",
            "title",
            "original_title",
            "maker",
            "release_date",
            "content_type",
            "dlsite_url",
            "metadata_json",
            "last_refreshed_at",
        ]
    )


def _upsert_source_candidate(job: Job, result: dict[str, Any]) -> None:
    if isinstance(result.get("results"), list):
        for item in result["results"]:
            if isinstance(item, dict):
                _upsert_source_candidate(job, {**item, "status": "found", "source": result.get("source")})
        return
    if result.get("status") != "found" or not result.get("url"):
        return
    work = None
    work_id = job.params_json.get("work_id")
    if work_id:
        work = Work.objects.filter(pk=work_id).first()
    SourceCandidate.objects.update_or_create(
        work=work,
        source=str(result.get("source") or job.params_json.get("source") or "unknown"),
        url=str(result["url"]),
        defaults={
            "title": str(result.get("title") or ""),
            "maker_hint": str(result.get("circle_name") or ""),
            "score": 1.0,
            "status": "candidate",
            "raw_json": result,
        },
    )


def _update_source_candidate_from_thread(source_candidate_id: int, result: dict[str, Any]) -> None:
    source = SourceCandidate.objects.filter(pk=source_candidate_id).first()
    if source is None:
        return
    status = str(result.get("status") or "unknown")
    source.status = "inspected" if status == "found" else status
    source.requires_login = status == "requires_login"
    source.requires_payment = bool(result.get("requires_payment"))
    if result.get("title"):
        source.title = str(result["title"])
    source.raw_json = {**source.raw_json, "thread": result}
    source.save(update_fields=["status", "requires_login", "requires_payment", "title", "raw_json", "updated_at"])


def _update_download_task_manifest(download_task_id: int, result: dict[str, Any]) -> None:
    task = DownloadTask.objects.filter(pk=download_task_id).first()
    if task is None:
        return
    status = str(result.get("status") or "unknown")
    task.status = "manifest_ready" if status == "manifest" else status
    task.bytes_total = int(result.get("bytes_total") or 0)
    task.progress = 1.0 if status == "manifest" else 0.0
    task.manifest_json = result
    if result.get("error"):
        task.error = str(result["error"])
    task.save(update_fields=["status", "bytes_total", "progress", "manifest_json", "error"])
    if status == "manifest":
        _sync_asmr_one_manifest_files(task, result)


def _run_asmr_one_download(task: DownloadTask, current: dict[str, str], limit: int | None) -> dict[str, Any]:
    manifest_dir = settings.DATA_DIR / "downloads" / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = manifest_dir / f"task-{task.id}.json"
    manifest_path.write_text(json.dumps(task.manifest_json, ensure_ascii=False, indent=2), encoding="utf-8")
    output_root = Path(current.get("download_root") or (settings.DATA_DIR / "downloads" / "files"))
    output_dir = output_root / f"task-{task.id}"
    task.status = "downloading"
    task.target_dir = str(output_dir)
    task.save(update_fields=["status", "target_dir"])
    result = CrawlerProjectAdapter(current.get("crawler_project_root")).asmr_one_download_manifest(str(manifest_path), str(output_dir), limit=limit)
    failed_count = sum(
        1
        for row in result.get("results", [])
        if isinstance(row, dict) and row.get("status") not in {"downloaded", "skipped"}
    )
    if result.get("status") == "completed" and int(result.get("selected") or 0) == 0:
        task.status = "download_noop"
    elif result.get("status") == "completed" and failed_count == 0:
        task.status = "downloaded"
    elif failed_count:
        task.status = "download_review"
    else:
        task.status = str(result.get("status") or "failed")
    task.progress = 1.0 if result.get("status") == "completed" else task.progress
    task.bytes_done = sum(int(row.get("bytes_done") or 0) for row in result.get("results", []) if isinstance(row, dict))
    task.target_path = str(output_dir)
    task.manifest_json = {**task.manifest_json, "download": result}
    task.finished_at = timezone.now()
    task.save(update_fields=["status", "progress", "bytes_done", "target_path", "manifest_json", "finished_at"])
    _sync_asmr_one_download_results(task, result)
    return result


def _sync_asmr_one_manifest_files(task: DownloadTask, manifest: dict[str, Any]) -> None:
    tracks = manifest.get("tracks") if isinstance(manifest.get("tracks"), list) else []
    seen_urls: set[str] = set()
    for index, track in enumerate(tracks, start=1):
        if not isinstance(track, dict):
            continue
        url = str(track.get("url") or "")
        relative_path = str(track.get("path") or track.get("title") or "")
        lookup = {"task": task, "url": url} if url else {"task": task, "relative_path": relative_path}
        defaults = {
            "work": task.work,
            "source_candidate": task.source_candidate,
            "source": task.source,
            "file_type": str(track.get("type") or ""),
            "title": str(track.get("title") or relative_path or f"track {index}"),
            "relative_path": relative_path,
            "status": "manifest_ready" if url else "skipped",
            "bytes_expected": int(track.get("size") or 0),
            "metadata_json": {"track": track, "index": index},
        }
        file_row, _created = DownloadFile.objects.update_or_create(defaults=defaults, **lookup)
        if url:
            seen_urls.add(url)
        elif file_row.url:
            seen_urls.add(file_row.url)
    if seen_urls:
        DownloadFile.objects.filter(task=task).exclude(url__in=seen_urls).delete()


def _sync_asmr_one_download_results(task: DownloadTask, result: dict[str, Any]) -> None:
    rows = result.get("results") if isinstance(result.get("results"), list) else []
    for row in rows:
        if not isinstance(row, dict):
            continue
        url = str(row.get("url") or "")
        target_path = str(row.get("target_path") or "")
        file_row = DownloadFile.objects.filter(task=task, url=url).first() if url else None
        if file_row is None and target_path:
            file_row = DownloadFile.objects.filter(task=task, target_path=target_path).first()
        if file_row is None:
            file_row = DownloadFile.objects.create(
                task=task,
                work=task.work,
                source_candidate=task.source_candidate,
                source=task.source,
                url=url,
                target_path=target_path,
                title=Path(target_path).name if target_path else "download result",
            )
        status = str(row.get("status") or "unknown")
        file_row.status = status
        file_row.target_path = target_path or file_row.target_path
        file_row.bytes_done = int(row.get("bytes_done") or 0)
        file_row.bytes_expected = int(row.get("expected_size") or file_row.bytes_expected or 0)
        file_row.sha256 = str(row.get("sha256") or "")
        file_row.error = str(row.get("error") or row.get("reason") or "")
        file_row.metadata_json = {**file_row.metadata_json, "download": row}
        file_row.save(
            update_fields=[
                "status",
                "target_path",
                "bytes_done",
                "bytes_expected",
                "sha256",
                "error",
                "metadata_json",
                "updated_at",
            ]
        )


def _scan_download_local_files(task: DownloadTask, scan_root: str, *, compute_hash: bool = False) -> dict[str, Any]:
    root = Path(scan_root)
    if not root.exists():
        task.status = "local_scan_missing"
        task.error = f"scan root not found: {root}"
        task.manifest_json = {**task.manifest_json, "local_scan": {"status": "missing", "scan_root": str(root), "files": 0}}
        task.save(update_fields=["status", "error", "manifest_json"])
        return task.manifest_json["local_scan"]

    file_paths = [root] if root.is_file() else [path for path in root.rglob("*") if path.is_file()]
    existing_by_target = {row.target_path: row for row in DownloadFile.objects.filter(task=task).exclude(target_path="")}
    existing_by_rel = {row.relative_path.replace("\\", "/"): row for row in DownloadFile.objects.filter(task=task).exclude(relative_path="")}
    updated = 0
    created = 0
    bytes_total = 0
    for path in file_paths:
        stat = path.stat()
        bytes_total += stat.st_size
        relative_path = path.name if root.is_file() else path.relative_to(root).as_posix()
        file_row = existing_by_target.get(str(path)) or existing_by_rel.get(relative_path)
        if file_row is None:
            file_row = DownloadFile.objects.create(
                task=task,
                work=task.work,
                source_candidate=task.source_candidate,
                source=task.source,
                file_type="local_file",
                title=path.name,
                relative_path=relative_path,
            )
            created += 1
        else:
            updated += 1
        file_row.status = "local_found"
        file_row.target_path = str(path)
        file_row.bytes_done = stat.st_size
        file_row.bytes_expected = file_row.bytes_expected or stat.st_size
        if compute_hash:
            file_row.sha256 = _sha256_file(path)
        file_row.metadata_json = {**file_row.metadata_json, "local_scan": {"root": str(root), "mtime": stat.st_mtime}}
        update_fields = ["status", "target_path", "bytes_done", "bytes_expected", "metadata_json", "updated_at"]
        if compute_hash:
            update_fields.append("sha256")
        file_row.save(update_fields=update_fields)

    missing = DownloadFile.objects.filter(task=task).exclude(status="local_found").count()
    summary = {
        "status": "scanned",
        "scan_root": str(root),
        "files": len(file_paths),
        "updated": updated,
        "created": created,
        "missing_known_files": missing,
        "bytes_total": bytes_total,
        "compute_hash": compute_hash,
    }
    task.status = "local_scanned" if file_paths else "local_scan_empty"
    task.bytes_done = bytes_total or task.bytes_done
    task.target_path = str(root)
    task.manifest_json = {**task.manifest_json, "local_scan": summary}
    task.finished_at = timezone.now()
    task.save(update_fields=["status", "bytes_done", "target_path", "manifest_json", "finished_at"])
    return summary


def _run_whisperx_task(task: TranslationTask, current: dict[str, str]) -> dict[str, Any]:
    task.status = "running"
    task.save(update_fields=["status"])
    formats = task.settings_json.get("formats") if isinstance(task.settings_json.get("formats"), list) else ["txt", "srt", "json"]
    dry_run = bool(task.settings_json.get("dry_run", True))
    try:
        result = WhisperXAdapter(current.get("whisperx_project_root")).transcribe_translate(
            task.input_path,
            task.output_dir,
            language=task.language,
            translate_to=task.translate_to,
            formats=[str(item) for item in formats],
            dry_run=dry_run,
        )
    except Exception as exc:
        task.status = "failed"
        task.error = str(exc)
        task.finished_at = timezone.now()
        task.save(update_fields=["status", "error", "finished_at"])
        raise
    task.status = "completed" if result.get("status") in {"completed", "dry_run"} else str(result.get("status") or "failed")
    task.result_json = result
    task.error = str(result.get("error") or "")
    task.finished_at = timezone.now()
    task.save(update_fields=["status", "result_json", "error", "finished_at"])
    return result


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            if chunk:
                digest.update(chunk)
    return digest.hexdigest()


def _job_log_path(job: Job) -> Path:
    log_dir = settings.DATA_DIR / "logs" / "jobs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / f"{job.id}.log"


def _append_log(path: Path, message: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = timezone.now().isoformat()
    with path.open("a", encoding="utf-8") as stream:
        stream.write(f"[{timestamp}] {message}\n")
