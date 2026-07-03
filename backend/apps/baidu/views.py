from __future__ import annotations

from pathlib import Path

from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.adapters.anime_backup import AnimeBackupAdapter
from apps.baidu.models import OrganizePlan, OrganizePlanItem
from apps.baidu.serializers import OrganizePlanItemSerializer, OrganizePlanSerializer
from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer
from apps.settings_app.views import get_hub_settings


class OrganizePlanListView(generics.ListAPIView):
    queryset = OrganizePlan.objects.all().order_by("-created_at")[:100]
    serializer_class = OrganizePlanSerializer


@api_view(["GET"])
def baidu_status(_request):
    current = get_hub_settings()
    return Response({"anime_backup": AnimeBackupAdapter(current.get("anime_backup_root")).health()})


@api_view(["GET"])
def plan_detail(request, pk: int):
    try:
        plan = OrganizePlan.objects.get(pk=pk)
    except OrganizePlan.DoesNotExist:
        return Response({"error": "plan not found"}, status=status.HTTP_404_NOT_FOUND)
    items = OrganizePlanItem.objects.filter(plan=plan).order_by("action", "source_path")
    action = str(request.query_params.get("action") or "").strip()
    if action:
        items = items.filter(action=action)
    items = items[:500]
    return Response(
        {
            "plan": OrganizePlanSerializer(plan).data,
            "items": OrganizePlanItemSerializer(items, many=True).data,
        }
    )


@api_view(["POST"])
def create_remote_plan(request):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    listing = str(request.data.get("listing") or "").strip()
    if listing and not Path(listing).exists():
        return Response({"error": f"listing not found: {listing}"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        workers = int(request.data.get("workers") or 20)
        raw_limit = request.data.get("limit")
        limit = int(raw_limit) if raw_limit not in {None, ""} else None
    except (TypeError, ValueError):
        return Response({"error": "workers and limit must be numbers"}, status=status.HTTP_400_BAD_REQUEST)
    params = {
        "listing": listing,
        "remote_root": str(request.data.get("remote_root") or "/同人ASMR"),
        "include_non_asmr": bool(request.data.get("include_non_asmr")),
        "workers": workers,
    }
    if limit is not None:
        params["limit"] = limit
    job = Job.objects.create(job_type="baidu_remote_plan", params_json=params)
    return Response(JobSerializer(job).data, status=status.HTTP_201_CREATED)
