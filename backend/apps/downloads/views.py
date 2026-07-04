from __future__ import annotations

from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.downloads.models import DownloadFile, DownloadTask
from apps.downloads.serializers import DownloadTaskSerializer
from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer
from apps.sources.models import SourceCandidate


class DownloadTaskListView(generics.ListAPIView):
    serializer_class = DownloadTaskSerializer

    def get_queryset(self):
        work_id = self.request.query_params.get("work_id")
        qs = DownloadTask.objects.all()
        if work_id:
            qs = qs.filter(work_id=work_id)
        return qs.order_by("-created_at")[:200]


class DownloadTaskDetailView(generics.RetrieveAPIView):
    queryset = DownloadTask.objects.all()
    serializer_class = DownloadTaskSerializer


@api_view(["POST"])
def create_manifest_task(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    source_id = request.data.get("source_candidate_id")
    try:
        source = SourceCandidate.objects.get(pk=source_id)
    except SourceCandidate.DoesNotExist:
        return Response({"error": "source candidate not found"}, status=status.HTTP_404_NOT_FOUND)
    if source.source != "asmr.one":
        return Response({"error": "only asmr.one manifest is supported"}, status=status.HTTP_400_BAD_REQUEST)
    product_id = source.work.product_id if source.work else str(source.raw_json.get("product_id") or "")
    if not product_id:
        return Response({"error": "product_id missing"}, status=status.HTTP_400_BAD_REQUEST)
    task = DownloadTask.objects.create(
        work=source.work,
        source_candidate=source,
        source=source.source,
        url=source.url,
        status="manifest_queued",
    )
    job = Job.objects.create(
        job_type="asmr_one_manifest",
        params_json={"download_task_id": task.id, "source_candidate_id": source.id, "product_id": product_id},
    )
    return Response({"download_task": DownloadTaskSerializer(task).data, "job": JobSerializer(job).data}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def create_north_plus_manifest(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    source_id = request.data.get("source_candidate_id")
    try:
        source = SourceCandidate.objects.get(pk=source_id)
    except SourceCandidate.DoesNotExist:
        return Response({"error": "source candidate not found"}, status=status.HTTP_404_NOT_FOUND)
    if source.source != "north-plus":
        return Response({"error": "only north-plus manifest is supported"}, status=status.HTTP_400_BAD_REQUEST)
    thread = source.raw_json.get("thread") if isinstance(source.raw_json.get("thread"), dict) else {}
    links = thread.get("links") if isinstance(thread.get("links"), list) else []
    if not links:
        return Response({"error": "source candidate has no visible links"}, status=status.HTTP_400_BAD_REQUEST)
    payment_summary = thread.get("payment_summary") if isinstance(thread.get("payment_summary"), dict) else {}
    requires_payment = bool(source.requires_payment or thread.get("requires_payment") or payment_summary.get("requires_payment"))
    task = DownloadTask.objects.create(
        work=source.work,
        source_candidate=source,
        source=source.source,
        url=source.url,
        status="auth_required" if requires_payment else "manifest_ready",
        manifest_json={
            "source": "north-plus",
            "source_candidate_id": source.id,
            "requires_payment": requires_payment,
            "payment_summary": payment_summary,
            "links": links,
            "link_count": len(links),
            "thread": thread,
        },
    )
    _sync_north_plus_link_files(task, links)
    return Response({"download_task": DownloadTaskSerializer(task).data}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def execute_download_task(request, pk: int):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        task = DownloadTask.objects.get(pk=pk)
    except DownloadTask.DoesNotExist:
        return Response({"error": "download task not found"}, status=status.HTTP_404_NOT_FOUND)
    if task.source != "asmr.one":
        return Response({"error": "only asmr.one download is supported"}, status=status.HTTP_400_BAD_REQUEST)
    if task.status != "manifest_ready":
        return Response({"error": "download task must be manifest_ready"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        raw_limit = request.data.get("limit")
        limit = int(raw_limit) if raw_limit not in {None, ""} else None
    except (TypeError, ValueError):
        return Response({"error": "limit must be a number"}, status=status.HTTP_400_BAD_REQUEST)
    expected = f"DOWNLOAD ASMR {task.id}"
    if limit != 0 and str(request.data.get("confirm_text") or "") != expected:
        return Response({"error": f"confirm_text must be: {expected}"}, status=status.HTTP_400_BAD_REQUEST)
    job = Job.objects.create(job_type="asmr_one_download", params_json={"download_task_id": task.id, "limit": limit})
    task.status = "download_queued"
    task.save(update_fields=["status"])
    return Response({"download_task": DownloadTaskSerializer(task).data, "job": JobSerializer(job).data}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def retry_download_task(_request, pk: int):
    try:
        task = DownloadTask.objects.get(pk=pk)
    except DownloadTask.DoesNotExist:
        return Response({"error": "download task not found"}, status=status.HTTP_404_NOT_FOUND)
    if not task.manifest_json.get("tracks"):
        return Response({"error": "download task has no manifest tracks"}, status=status.HTTP_400_BAD_REQUEST)
    task.status = "manifest_ready"
    task.error = ""
    task.progress = 1.0
    task.save(update_fields=["status", "error", "progress"])
    return Response(DownloadTaskSerializer(task).data)


@api_view(["POST"])
def scan_local_download_task(request, pk: int):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        task = DownloadTask.objects.get(pk=pk)
    except DownloadTask.DoesNotExist:
        return Response({"error": "download task not found"}, status=status.HTTP_404_NOT_FOUND)
    scan_root = str(request.data.get("scan_root") or task.target_path or task.target_dir or "").strip()
    if not scan_root:
        return Response({"error": "download task has no target path; pass scan_root"}, status=status.HTTP_400_BAD_REQUEST)
    job = Job.objects.create(
        job_type="download_local_scan",
        params_json={"download_task_id": task.id, "scan_root": scan_root, "compute_hash": bool(request.data.get("compute_hash"))},
    )
    task.status = "local_scan_queued"
    task.save(update_fields=["status"])
    return Response({"download_task": DownloadTaskSerializer(task).data, "job": JobSerializer(job).data}, status=status.HTTP_201_CREATED)


def _sync_north_plus_link_files(task: DownloadTask, links: list[str]) -> None:
    existing = {row.url: row for row in DownloadFile.objects.filter(task=task)}
    for index, link in enumerate(links, start=1):
        if not isinstance(link, str):
            continue
        defaults = {
            "work": task.work,
            "source_candidate": task.source_candidate,
            "source": task.source,
            "file_type": "link",
            "title": f"link {index}",
            "relative_path": "",
            "status": "manual_required",
            "metadata_json": {"index": index},
        }
        if link in existing:
            for key, value in defaults.items():
                setattr(existing[link], key, value)
            existing[link].save(update_fields=[*defaults.keys(), "updated_at"])
        else:
            DownloadFile.objects.create(task=task, url=link, **defaults)
