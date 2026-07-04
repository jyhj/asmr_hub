from __future__ import annotations

from django.urls import path

from apps.downloads import views

urlpatterns = [
    path("", views.DownloadTaskListView.as_view()),
    path("manifest/", views.create_manifest_task),
    path("north-plus-manifest/", views.create_north_plus_manifest),
    path("<int:pk>/", views.DownloadTaskDetailView.as_view()),
    path("<int:pk>/execute/", views.execute_download_task),
    path("<int:pk>/retry/", views.retry_download_task),
    path("<int:pk>/scan-local/", views.scan_local_download_task),
]
