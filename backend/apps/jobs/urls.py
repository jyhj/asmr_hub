from __future__ import annotations

from django.urls import path

from apps.jobs import views

urlpatterns = [
    path("", views.JobListView.as_view()),
    path("<int:pk>/", views.JobDetailView.as_view()),
]
