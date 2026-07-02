from __future__ import annotations

from django.contrib import admin

from apps.baidu.models import BaiduFile, OrganizePlan, OrganizePlanItem

admin.site.register(BaiduFile)
admin.site.register(OrganizePlan)
admin.site.register(OrganizePlanItem)
