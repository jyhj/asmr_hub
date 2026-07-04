from __future__ import annotations

from django.urls import path

from apps.works import views

urlpatterns = [
    path("", views.WorkListView.as_view()),
    path("lookup/", views.lookup_work),
    path("batch-import/", views.batch_import_works),
    path("<int:pk>/overview/", views.work_overview),
    path("<int:pk>/", views.WorkDetailView.as_view()),
]
