from __future__ import annotations

from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer
from apps.sources.models import SourceCandidate
from apps.sources.serializers import SourceCandidateSerializer
from apps.works.models import Work


class SourceCandidateListView(generics.ListAPIView):
    serializer_class = SourceCandidateSerializer

    def get_queryset(self):
        work_id = self.request.query_params.get("work_id")
        qs = SourceCandidate.objects.all()
        if work_id:
            qs = qs.filter(work_id=work_id)
        return qs.order_by("-score", "-created_at")[:200]


@api_view(["POST"])
def search_asmr_one(request):
    return _create_source_search_job(request, source="asmr_one", job_type="asmr_one_search")


@api_view(["POST"])
def search_north_plus(request):
    return _create_source_search_job(request, source="north_plus", job_type="north_plus_search")


@api_view(["POST"])
def inspect_source(request, pk: int):
    try:
        source = SourceCandidate.objects.get(pk=pk)
    except SourceCandidate.DoesNotExist:
        return Response({"error": "source candidate not found"}, status=status.HTTP_404_NOT_FOUND)
    if source.source != "north-plus":
        return Response({"error": "only north-plus source inspection is supported"}, status=status.HTTP_400_BAD_REQUEST)
    job = Job.objects.create(
        job_type="north_plus_thread",
        params_json={
            "source_candidate_id": source.id,
            "url": source.url,
            "work_id": source.work_id,
        },
    )
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)


def _create_source_search_job(request, *, source: str, job_type: str):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    work_id = request.data.get("work_id")
    query = str(request.data.get("query") or "").strip()
    work = None
    if work_id:
        try:
            work = Work.objects.get(pk=work_id)
        except Work.DoesNotExist:
            return Response({"error": "work not found"}, status=status.HTTP_404_NOT_FOUND)
    if not query and work is not None:
        query = work.product_id
    if not query:
        return Response({"error": "query or work_id is required"}, status=status.HTTP_400_BAD_REQUEST)
    job = Job.objects.create(
        job_type=job_type,
        params_json={
            "source": source,
            "query": query,
            "work_id": work.id if work else None,
            "product_id": work.product_id if work else "",
        },
    )
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)
