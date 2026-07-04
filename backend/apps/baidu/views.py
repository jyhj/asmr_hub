from __future__ import annotations

from pathlib import Path

from rest_framework import generics, status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.adapters.anime_backup import AnimeBackupAdapter
from apps.audit.models import AuditEvent
from apps.baidu.models import OrganizeApplyResult, OrganizePlan, OrganizePlanItem
from apps.baidu.serializers import OrganizeApplyResultSerializer, OrganizePlanItemSerializer, OrganizePlanSerializer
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
    apply_results = OrganizeApplyResult.objects.filter(plan=plan).order_by("-created_at", "status")
    apply_status = str(request.query_params.get("apply_status") or "").strip()
    if apply_status:
        apply_results = apply_results.filter(status=apply_status)
    apply_results = apply_results[:200]
    return Response(
        {
            "plan": OrganizePlanSerializer(plan).data,
            "items": OrganizePlanItemSerializer(items, many=True).data,
            "apply_results": OrganizeApplyResultSerializer(apply_results, many=True).data,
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


@api_view(["POST"])
def apply_remote_plan(request, pk: int):
    if not isinstance(request.data, dict):
        return Response({"error": "payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        plan = OrganizePlan.objects.get(pk=pk)
    except OrganizePlan.DoesNotExist:
        return Response({"error": "plan not found"}, status=status.HTTP_404_NOT_FOUND)
    files = plan.summary_json.get("files") if isinstance(plan.summary_json.get("files"), dict) else {}
    plan_path = str(files.get("jsonl") or "")
    if not plan_path:
        return Response({"error": "plan jsonl path missing"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        raw_limit = request.data.get("limit")
        limit = int(raw_limit) if raw_limit not in {None, ""} else None
    except (TypeError, ValueError):
        return Response({"error": "limit must be a number"}, status=status.HTTP_400_BAD_REQUEST)

    execute = bool(request.data.get("execute"))
    risk_level = "high" if execute else "medium"
    expected = f"EXECUTE BAIDU PLAN {plan.id}"
    if execute and str(request.data.get("confirm_text") or "") != expected:
        return Response({"error": f"confirm_text must be: {expected}"}, status=status.HTTP_400_BAD_REQUEST)

    audit = AuditEvent.objects.create(
        event_type="baidu_remote_apply",
        risk_level=risk_level,
        summary=f"{'Execute' if execute else 'Dry-run'} Baidu remote plan #{plan.id}",
        params_json={"plan_id": plan.id, "plan_path": plan_path, "execute": execute, "limit": limit},
        confirmed_by_user=execute,
    )
    job = Job.objects.create(
        job_type="baidu_remote_apply",
        params_json={"plan_id": plan.id, "plan_path": plan_path, "execute": execute, "limit": limit, "audit_id": audit.id},
    )
    return Response({"job": JobSerializer(job).data, "audit_id": audit.id}, status=status.HTTP_201_CREATED)
