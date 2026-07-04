from __future__ import annotations

from django.urls import path

from apps.baidu import views

urlpatterns = [
    path("status/", views.baidu_status),
    path("plans/", views.OrganizePlanListView.as_view()),
    path("plans/create/", views.create_remote_plan),
    path("plans/<int:pk>/apply/", views.apply_remote_plan),
    path("plans/<int:pk>/retry-plan/", views.create_retry_plan),
    path("plans/<int:pk>/", views.plan_detail),
]
