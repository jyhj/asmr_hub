from __future__ import annotations

from rest_framework import serializers

from apps.translations.models import TranslationTask


class TranslationTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = TranslationTask
        fields = "__all__"
