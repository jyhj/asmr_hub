from __future__ import annotations

from rest_framework import serializers

from apps.sources.models import SourceCandidate


class SourceCandidateSerializer(serializers.ModelSerializer):
    class Meta:
        model = SourceCandidate
        fields = "__all__"
