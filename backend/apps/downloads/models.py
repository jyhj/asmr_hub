from __future__ import annotations

from django.db import models


class DownloadTask(models.Model):
    work = models.ForeignKey("works.Work", on_delete=models.SET_NULL, related_name="download_tasks", null=True, blank=True)
    source_candidate = models.ForeignKey("sources.SourceCandidate", on_delete=models.SET_NULL, null=True, blank=True)
    source = models.CharField(max_length=64)
    url = models.URLField(max_length=2048)
    status = models.CharField(max_length=32, default="pending", db_index=True)
    target_dir = models.CharField(max_length=1024, blank=True)
    target_path = models.CharField(max_length=2048, blank=True)
    progress = models.FloatField(default=0.0)
    bytes_done = models.BigIntegerField(default=0)
    bytes_total = models.BigIntegerField(default=0)
    error = models.TextField(blank=True)
    manifest_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
