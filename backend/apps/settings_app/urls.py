from __future__ import annotations

from django.urls import path

from apps.settings_app import views

urlpatterns = [
    path("", views.settings_view),
    path("check-projects/", views.check_projects),
    path("check-paths/", views.check_paths),
]
