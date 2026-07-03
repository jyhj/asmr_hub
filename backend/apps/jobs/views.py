from __future__ import annotations

from pathlib import Path

from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer


class JobListView(generics.ListAPIView):
    queryset = Job.objects.all()[:200]
    serializer_class = JobSerializer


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
    new_job = Job.objects.create(job_type=job.job_type, params_json=job.params_json)
    return Response(JobSerializer(new_job).data, status=status.HTTP_201_CREATED)
