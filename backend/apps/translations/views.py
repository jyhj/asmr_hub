from __future__ import annotations

from pathlib import Path

from django.conf import settings
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.downloads.models import DownloadFile
from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer
from apps.translations.models import TranslationTask
from apps.translations.serializers import TranslationTaskSerializer
from apps.works.models import Work


class TranslationTaskListView(generics.ListAPIView):
    serializer_class = TranslationTaskSerializer

    def get_queryset(self):
        work_id = self.request.query_params.get("work_id")
        qs = TranslationTask.objects.all()
        if work_id:
            qs = qs.filter(work_id=work_id)
        return qs.order_by("-created_at")[:200]


class TranslationTaskDetailView(generics.RetrieveAPIView):
    queryset = TranslationTask.objects.all()
    serializer_class = TranslationTaskSerializer


@api_view(["POST"])
def create_translation_task(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    input_path = str(request.data.get("input_path") or "").strip()
    work = None
    download_file_id = request.data.get("download_file_id")
    if download_file_id:
        file_row = DownloadFile.objects.filter(pk=download_file_id).first()
        if file_row is None:
            return Response({"error": "download file not found"}, status=status.HTTP_404_NOT_FOUND)
        input_path = file_row.target_path or input_path
        work = file_row.work
    work_id = request.data.get("work_id")
    if work is None and work_id:
        work = Work.objects.filter(pk=work_id).first()
        if work is None:
            return Response({"error": "work not found"}, status=status.HTTP_404_NOT_FOUND)
    if not input_path:
        return Response({"error": "input_path or download_file_id is required"}, status=status.HTTP_400_BAD_REQUEST)
    if not Path(input_path).exists():
        return Response({"error": f"input file not found: {input_path}"}, status=status.HTTP_400_BAD_REQUEST)

    output_dir = str(request.data.get("output_dir") or "").strip()
    if not output_dir:
        output_dir = str(settings.DATA_DIR / "translations" / f"task-input-{Path(input_path).stem}")
    task = TranslationTask.objects.create(
        work=work,
        input_path=input_path,
        mode=str(request.data.get("mode") or "transcribe_translate"),
        status="queued",
        output_dir=output_dir,
        language=str(request.data.get("language") or "ja"),
        translate_to=str(request.data.get("translate_to") or "zh"),
        settings_json={
            "formats": request.data.get("formats") or ["txt", "srt", "json"],
            "dry_run": bool(request.data.get("dry_run", True)),
            "download_file_id": download_file_id,
        },
    )
    job = Job.objects.create(job_type="whisperx_transcribe", params_json={"translation_task_id": task.id})
    return Response({"translation_task": TranslationTaskSerializer(task).data, "job": JobSerializer(job).data}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def retry_translation_task(_request, pk: int):
    task = TranslationTask.objects.filter(pk=pk).first()
    if task is None:
        return Response({"error": "translation task not found"}, status=status.HTTP_404_NOT_FOUND)
    task.status = "queued"
    task.error = ""
    task.save(update_fields=["status", "error"])
    job = Job.objects.create(job_type="whisperx_transcribe", params_json={"translation_task_id": task.id})
    return Response({"translation_task": TranslationTaskSerializer(task).data, "job": JobSerializer(job).data}, status=status.HTTP_201_CREATED)
