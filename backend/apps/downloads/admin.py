from __future__ import annotations

from django.contrib import admin

from apps.downloads.models import DownloadTask

admin.site.register(DownloadTask)
