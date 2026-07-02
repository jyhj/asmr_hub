from __future__ import annotations

from django.contrib import admin

from apps.sources.models import SourceCandidate

admin.site.register(SourceCandidate)
