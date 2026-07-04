from __future__ import annotations

from django.contrib import admin
from django.urls import include, path
from rest_framework.decorators import api_view
from rest_framework.response import Response


@api_view(["GET"])
def health(_request):
    return Response({"status": "ok", "service": "asmr-hub"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/works/", include("apps.works.urls")),
    path("api/sources/", include("apps.sources.urls")),
    path("api/baidu/", include("apps.baidu.urls")),
    path("api/downloads/", include("apps.downloads.urls")),
    path("api/translations/", include("apps.translations.urls")),
    path("api/jobs/", include("apps.jobs.urls")),
    path("api/settings/", include("apps.settings_app.urls")),
]
