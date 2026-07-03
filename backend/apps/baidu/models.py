from __future__ import annotations

from django.db import models


class BaiduFile(models.Model):
    fs_id = models.CharField(max_length=64, db_index=True)
    path = models.CharField(max_length=2048, unique=True)
    name = models.CharField(max_length=512)
    size = models.BigIntegerField(default=0)
    md5 = models.CharField(max_length=64, blank=True)
    is_dir = models.BooleanField(default=False)
    product_id = models.CharField(max_length=32, blank=True, db_index=True)
    maker_hint = models.CharField(max_length=256, blank=True)
    content_type_hint = models.CharField(max_length=64, blank=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    raw_json = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["path"]


class OrganizePlan(models.Model):
    scope = models.CharField(max_length=64, default="baidu_remote")
    remote_root = models.CharField(max_length=512, default="/同人ASMR")
    dry_run = models.BooleanField(default=True)
    include_non_asmr = models.BooleanField(default=False)
    status = models.CharField(max_length=32, default="planned", db_index=True)
    summary_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    executed_at = models.DateTimeField(null=True, blank=True)


class OrganizePlanItem(models.Model):
    plan = models.ForeignKey(OrganizePlan, on_delete=models.CASCADE, related_name="items")
    source_path = models.CharField(max_length=2048)
    target_path = models.CharField(max_length=2048, blank=True)
    action = models.CharField(max_length=32, db_index=True)
    reason = models.TextField(blank=True)
    product_id = models.CharField(max_length=32, blank=True)
    maker = models.CharField(max_length=256, blank=True)
    title = models.CharField(max_length=512, blank=True)
    release_date = models.CharField(max_length=32, blank=True)
    conflict_key = models.CharField(max_length=2048, blank=True)
    metadata_json = models.JSONField(default=dict, blank=True)


class OrganizeApplyResult(models.Model):
    plan = models.ForeignKey(OrganizePlan, on_delete=models.CASCADE, related_name="apply_results")
    status = models.CharField(max_length=64, db_index=True)
    source_path = models.CharField(max_length=2048, blank=True)
    target_path = models.CharField(max_length=2048, blank=True)
    error = models.TextField(blank=True)
    raw_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "status"]
