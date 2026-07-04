from __future__ import annotations

from django.urls import path

from apps.jobs import views

urlpatterns = [
    path("", views.JobListView.as_view()),
    path("create/", views.create_job),
    path("pipeline/", views.create_pipeline),
    path("<int:pk>/children/", views.job_children),
    path("<int:pk>/resume/", views.resume_pipeline),
    path("<int:pk>/logs/", views.job_logs),
    path("<int:pk>/cancel/", views.cancel_job),
    path("<int:pk>/retry/", views.retry_job),
    path("<int:pk>/", views.JobDetailView.as_view()),
]
