from __future__ import annotations

from django.db import models


class AuditEvent(models.Model):
    event_type = models.CharField(max_length=128, db_index=True)
    risk_level = models.CharField(max_length=32, default="low", db_index=True)
    summary = models.CharField(max_length=512)
    params_json = models.JSONField(default=dict, blank=True)
    result_json = models.JSONField(default=dict, blank=True)
    confirmed_by_user = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
