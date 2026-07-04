from __future__ import annotations

from rest_framework import serializers

from apps.jobs.models import Job


class JobSerializer(serializers.ModelSerializer):
    child_count = serializers.SerializerMethodField()

    def get_child_count(self, obj: Job) -> int:
        return obj.children.count()

    class Meta:
        model = Job
        fields = "__all__"
