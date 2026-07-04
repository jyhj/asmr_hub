from __future__ import annotations

import re

from django.utils import timezone
from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.adapters.anime_backup import AnimeBackupAdapter
from apps.baidu.models import BaiduFile
from apps.downloads.models import DownloadTask
from apps.jobs.models import Job
from apps.sources.models import SourceCandidate
from apps.translations.models import TranslationTask
from apps.works.models import Work
from apps.works.serializers import WorkSerializer

PRODUCT_ID_RE = re.compile(r"^(RJ|RE|VJ|BJ)\s*[-_ ]?\s*(\d{6,10})$", re.IGNORECASE)


class WorkListView(generics.ListAPIView):
    serializer_class = WorkSerializer

    def get_queryset(self):
        query = str(self.request.query_params.get("q") or "").strip()
        qs = Work.objects.all()
        if query:
            qs = qs.filter(product_id__icontains=query) | qs.filter(title__icontains=query) | qs.filter(maker__icontains=query)
        return qs.order_by("product_id")[:200]


class WorkDetailView(generics.RetrieveAPIView):
    queryset = Work.objects.all()
    serializer_class = WorkSerializer


@api_view(["POST"])
def lookup_work(request):
    product_id = _normalize_product_id(str(request.data.get("product_id") or ""))
    if not product_id:
        return Response({"error": "product_id must look like RJ01234567"}, status=status.HTTP_400_BAD_REQUEST)

    adapter = AnimeBackupAdapter()
    result = adapter.dlsite_lookup(product_id)
    payload = result.get("result") or result
    work, _created = Work.objects.update_or_create(
        product_id=product_id,
        defaults={
            "product_type": product_id[:2],
            "title": payload.get("title") or product_id,
            "original_title": payload.get("original_title") or "",
            "maker": payload.get("maker") or "",
            "release_date": payload.get("release_date") or None,
            "content_type": payload.get("content_type_hint") or "",
            "dlsite_url": payload.get("url") or "",
            "metadata_json": payload,
            "last_refreshed_at": timezone.now(),
        },
    )
    return Response(WorkSerializer(work).data)


@api_view(["POST"])
def batch_import_works(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    text = str(request.data.get("text") or "")
    product_ids = _extract_product_ids(text)
    if not product_ids:
        return Response({"error": "no RJ/RE/VJ/BJ product IDs found"}, status=status.HTTP_400_BAD_REQUEST)

    lookup_metadata = bool(request.data.get("lookup_metadata", True))
    search_asmr_one = bool(request.data.get("search_asmr_one", False))
    search_north_plus = bool(request.data.get("search_north_plus", False))

    works = []
    jobs = []
    created_count = 0
    for product_id in product_ids:
        work, created = Work.objects.get_or_create(
            product_id=product_id,
            defaults={"product_type": product_id[:2], "title": product_id},
        )
        created_count += 1 if created else 0
        works.append(work)
        if lookup_metadata:
            jobs.append(Job.objects.create(job_type="dlsite_lookup", params_json={"product_id": product_id, "work_id": work.id}))
        if search_asmr_one:
            jobs.append(
                Job.objects.create(
                    job_type="asmr_one_search",
                    params_json={"source": "asmr_one", "query": product_id, "work_id": work.id, "product_id": product_id},
                )
            )
        if search_north_plus:
            jobs.append(
                Job.objects.create(
                    job_type="north_plus_search",
                    params_json={"source": "north_plus", "query": product_id, "work_id": work.id, "product_id": product_id},
                )
            )

    return Response(
        {
            "imported": len(works),
            "created": created_count,
            "existing": len(works) - created_count,
            "queued_jobs": len(jobs),
            "product_ids": product_ids,
            "works": WorkSerializer(works, many=True).data,
            "job_ids": [job.id for job in jobs],
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def work_overview(_request, pk: int):
    try:
        work = Work.objects.get(pk=pk)
    except Work.DoesNotExist:
        return Response({"error": "work not found"}, status=status.HTTP_404_NOT_FOUND)

    sources = list(SourceCandidate.objects.filter(work=work).values())
    baidu_matches = list(BaiduFile.objects.filter(product_id=work.product_id).values())
    downloads = list(DownloadTask.objects.filter(work=work).values())
    translations = list(TranslationTask.objects.filter(work=work).values())
    return Response(
        {
            "work": WorkSerializer(work).data,
            "summary": {
                "source_candidates": len(sources),
                "baidu_matches": len(baidu_matches),
                "downloads": len(downloads),
                "translations": len(translations),
                "needs_review": 0,
            },
            "sources": sources,
            "baidu": {
                "matches": baidu_matches,
                "organized": any(_is_baidu_file_organized(row.get("path", "")) for row in baidu_matches),
            },
            "downloads": downloads,
            "translations": translations,
            "review": [],
        }
    )


def _normalize_product_id(raw: str) -> str | None:
    match = PRODUCT_ID_RE.match(raw.strip())
    if not match:
        return None
    return f"{match.group(1).upper()}{match.group(2)}"


def _extract_product_ids(text: str) -> list[str]:
    seen: set[str] = set()
    product_ids: list[str] = []
    for match in re.finditer(r"\b(RJ|RE|VJ|BJ)\s*[-_ ]?\s*(\d{6,10})\b", text, re.IGNORECASE):
        product_id = f"{match.group(1).upper()}{match.group(2)}"
        if product_id not in seen:
            seen.add(product_id)
            product_ids.append(product_id)
    return product_ids


def _is_baidu_file_organized(path: str) -> bool:
    parts = [part for part in str(path).split("/") if part]
    return len(parts) >= 3 and parts[0] == "同人ASMR"
