from __future__ import annotations

from django.db import models


class Work(models.Model):
    product_id = models.CharField(max_length=32, unique=True, db_index=True)
    product_type = models.CharField(max_length=8, blank=True)
    title = models.CharField(max_length=512, blank=True)
    original_title = models.CharField(max_length=512, blank=True)
    maker = models.CharField(max_length=256, blank=True)
    release_date = models.DateField(null=True, blank=True)
    content_type = models.CharField(max_length=64, blank=True)
    dlsite_url = models.URLField(max_length=1024, blank=True)
    cover_url = models.URLField(max_length=1024, blank=True)
    metadata_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_refreshed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["product_id"]

    def __str__(self) -> str:
        return f"{self.product_id} {self.title}".strip()
