from __future__ import annotations

from django.contrib import admin

from apps.jobs.models import Job

admin.site.register(Job)
