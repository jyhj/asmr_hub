from __future__ import annotations

import traceback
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
from apps.downloads.models import DownloadTask
from apps.jobs.models import Job
from apps.settings_app.views import get_hub_settings
from apps.sources.models import SourceCandidate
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
    if job.job_type == "dlsite_lookup":
        product_id = str(params.get("product_id") or "").strip()
        if not product_id:
            raise ValueError("product_id is required")
        _append_log(log_path, f"Lookup DLsite metadata: {product_id}")
        return AnimeBackupAdapter(current.get("anime_backup_root")).dlsite_lookup(product_id)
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
    return result


def _job_log_path(job: Job) -> Path:
    log_dir = settings.DATA_DIR / "logs" / "jobs"
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir / f"{job.id}.log"


def _append_log(path: Path, message: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    timestamp = timezone.now().isoformat()
    with path.open("a", encoding="utf-8") as stream:
        stream.write(f"[{timestamp}] {message}\n")
