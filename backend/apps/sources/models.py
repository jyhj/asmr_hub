from __future__ import annotations

from django.db import models


class SourceCandidate(models.Model):
    work = models.ForeignKey("works.Work", on_delete=models.CASCADE, related_name="source_candidates", null=True, blank=True)
    source = models.CharField(max_length=64, db_index=True)
    url = models.URLField(max_length=2048)
    title = models.CharField(max_length=512, blank=True)
    maker_hint = models.CharField(max_length=256, blank=True)
    score = models.FloatField(default=0.0)
    status = models.CharField(max_length=32, default="candidate", db_index=True)
    price_hint = models.CharField(max_length=128, blank=True)
    requires_login = models.BooleanField(default=False)
    requires_payment = models.BooleanField(default=False)
    raw_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-score", "-created_at"]
