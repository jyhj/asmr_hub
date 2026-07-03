from __future__ import annotations

from rest_framework import serializers

from apps.baidu.models import OrganizePlan, OrganizePlanItem


class OrganizePlanSerializer(serializers.ModelSerializer):
    item_count = serializers.SerializerMethodField()

    def get_item_count(self, obj: OrganizePlan) -> int:
        return obj.items.count()

    class Meta:
        model = OrganizePlan
        fields = "__all__"


class OrganizePlanItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrganizePlanItem
        fields = "__all__"
