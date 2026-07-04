from __future__ import annotations

from pathlib import Path

from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer
from apps.works.models import Work


class JobListView(generics.ListAPIView):
    serializer_class = JobSerializer

    def get_queryset(self):
        parent_id = self.request.query_params.get("parent_id")
        qs = Job.objects.all()
        if parent_id:
            qs = qs.filter(parent_id=parent_id)
        return qs.order_by("-created_at")[:200]


class JobDetailView(generics.RetrieveAPIView):
    queryset = Job.objects.all()
    serializer_class = JobSerializer


@api_view(["POST"])
def create_job(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    job_type = str(request.data.get("job_type") or "").strip()
    if not job_type:
        return Response({"error": "job_type is required"}, status=status.HTTP_400_BAD_REQUEST)
    params = request.data.get("params") or {}
    if not isinstance(params, dict):
        return Response({"error": "params must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    job = Job.objects.create(job_type=job_type, params_json=params)
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def create_pipeline(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    template = str(request.data.get("template") or "full_work_discovery").strip()
    params = request.data.get("params") or {}
    if not isinstance(params, dict):
        return Response({"error": "params must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    job = Job.objects.create(job_type="pipeline_template", params_json={"template": template, **params})
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def job_children(_request, pk: int):
    if not Job.objects.filter(pk=pk).exists():
        return Response({"error": "job not found"}, status=status.HTTP_404_NOT_FOUND)
    children = Job.objects.filter(parent_id=pk).order_by("created_at")
    return Response(JobSerializer(children, many=True).data)


@api_view(["POST"])
def resume_pipeline(_request, pk: int):
    parent = Job.objects.filter(pk=pk).first()
    if parent is None:
        return Response({"error": "job not found"}, status=status.HTTP_404_NOT_FOUND)
    if parent.job_type != "pipeline_template":
        return Response({"error": "only pipeline_template jobs can be resumed"}, status=status.HTTP_400_BAD_REQUEST)
    work_ids = set()
    for child in Job.objects.filter(parent=parent):
        raw = child.params_json.get("work_id") if isinstance(child.params_json, dict) else None
        if raw:
            try:
                work_ids.add(int(raw))
            except (TypeError, ValueError):
                pass
    for product_id in parent.result_json.get("product_ids", []) if isinstance(parent.result_json, dict) else []:
        work = Work.objects.filter(product_id=product_id).first()
        if work:
            work_ids.add(work.id)
    created = [Job.objects.create(parent=parent, job_type="pipeline_resume_work", params_json={"work_id": work_id}).id for work_id in sorted(work_ids)]
    return Response({"created_job_ids": created, "count": len(created)}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def job_logs(_request, pk: int):
    try:
        job = Job.objects.get(pk=pk)
    except Job.DoesNotExist:
        return Response({"error": "job not found"}, status=status.HTTP_404_NOT_FOUND)
    if not job.log_path:
        return Response({"log": ""})
    path = Path(job.log_path)
    if not path.exists():
        return Response({"log": ""})
    return Response({"log": path.read_text(encoding="utf-8", errors="replace")})


@api_view(["POST"])
def cancel_job(_request, pk: int):
    try:
        job = Job.objects.get(pk=pk)
    except Job.DoesNotExist:
        return Response({"error": "job not found"}, status=status.HTTP_404_NOT_FOUND)
    if job.status not in {"queued", "running"}:
        return Response({"error": f"cannot cancel job in status {job.status}"}, status=status.HTTP_400_BAD_REQUEST)
    job.status = "cancelled"
    job.finished_at = timezone.now()
    job.save(update_fields=["status", "finished_at"])
    return Response(JobSerializer(job).data)


@api_view(["POST"])
def retry_job(_request, pk: int):
    try:
        job = Job.objects.get(pk=pk)
    except Job.DoesNotExist:
        return Response({"error": "job not found"}, status=status.HTTP_404_NOT_FOUND)
    new_job = Job.objects.create(job_type=job.job_type, params_json=job.params_json, parent=job.parent)
    return Response(JobSerializer(new_job).data, status=status.HTTP_201_CREATED)
