from __future__ import annotations

from pathlib import Path

from django.conf import settings
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.adapters.anime_backup import AnimeBackupAdapter
from apps.adapters.crawler_project import CrawlerProjectAdapter
from apps.adapters.whisperx import WhisperXAdapter
from apps.settings_app.models import HubSetting


def get_hub_settings() -> dict[str, str]:
    merged = {key: str(value) for key, value in settings.ASMR_HUB.items()}
    for row in HubSetting.objects.all():
        if isinstance(row.value, dict) and "value" in row.value:
            merged[row.key] = str(row.value["value"])
    return merged


@api_view(["GET", "PATCH"])
def settings_view(request):
    if request.method == "GET":
        return Response(get_hub_settings())

    if not isinstance(request.data, dict):
        return Response({"error": "settings payload must be an object"}, status=status.HTTP_400_BAD_REQUEST)

    allowed_keys = set(settings.ASMR_HUB.keys()) | {
        "download_root",
        "translated_output_root",
        "north_plus_browser_state",
        "proxy_list",
    }
    updated: dict[str, str] = {}
    for key, value in request.data.items():
        if key not in allowed_keys:
            return Response({"error": f"unknown setting: {key}"}, status=status.HTTP_400_BAD_REQUEST)
        text_value = str(value)
        HubSetting.objects.update_or_create(key=key, defaults={"value": {"value": text_value}})
        updated[key] = text_value
    return Response({"updated": updated, "settings": get_hub_settings()})


@api_view(["GET", "POST"])
def check_projects(_request):
    current = get_hub_settings()
    return Response(
        {
            "anime_backup": AnimeBackupAdapter(current.get("anime_backup_root")).health(),
            "crawler_project": CrawlerProjectAdapter(current.get("crawler_project_root")).health(),
            "whisperx": WhisperXAdapter(current.get("whisperx_project_root")).health(),
        }
    )


@api_view(["POST"])
def check_paths(request):
    raw_paths = request.data.get("paths") if isinstance(request.data, dict) else None
    if not isinstance(raw_paths, list):
        return Response({"error": "paths must be a list"}, status=status.HTTP_400_BAD_REQUEST)
    results = []
    for raw in raw_paths:
        path = Path(str(raw))
        results.append(
            {
                "path": str(path),
                "exists": path.exists(),
                "is_dir": path.is_dir(),
                "is_file": path.is_file(),
            }
        )
    return Response({"results": results})
