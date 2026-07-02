from __future__ import annotations

from django.db import models


class TranslationTask(models.Model):
    work = models.ForeignKey("works.Work", on_delete=models.SET_NULL, related_name="translation_tasks", null=True, blank=True)
    input_path = models.CharField(max_length=2048)
    mode = models.CharField(max_length=64, default="transcribe_translate")
    status = models.CharField(max_length=32, default="pending", db_index=True)
    output_dir = models.CharField(max_length=1024, blank=True)
    language = models.CharField(max_length=16, default="ja")
    translate_to = models.CharField(max_length=16, default="zh")
    settings_json = models.JSONField(default=dict, blank=True)
    result_json = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
