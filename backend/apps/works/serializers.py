from __future__ import annotations

from rest_framework import serializers

from apps.works.models import Work


class WorkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Work
        fields = "__all__"
