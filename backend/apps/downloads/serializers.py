from __future__ import annotations

from rest_framework import serializers

from apps.downloads.models import DownloadTask


class DownloadTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = DownloadTask
        fields = "__all__"
