from __future__ import annotations

from rest_framework import serializers

from apps.downloads.models import DownloadFile, DownloadTask


class DownloadFileSerializer(serializers.ModelSerializer):
    class Meta:
        model = DownloadFile
        fields = "__all__"


class DownloadTaskSerializer(serializers.ModelSerializer):
    files = DownloadFileSerializer(many=True, read_only=True)

    class Meta:
        model = DownloadTask
        fields = "__all__"
