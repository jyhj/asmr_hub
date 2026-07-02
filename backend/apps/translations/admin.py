from __future__ import annotations

from django.contrib import admin

from apps.translations.models import TranslationTask

admin.site.register(TranslationTask)
