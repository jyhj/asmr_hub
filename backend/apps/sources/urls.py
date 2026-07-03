from __future__ import annotations

from django.urls import path

from apps.sources import views

urlpatterns = [
    path("", views.SourceCandidateListView.as_view()),
    path("search-asmr-one/", views.search_asmr_one),
    path("search-north-plus/", views.search_north_plus),
    path("<int:pk>/inspect/", views.inspect_source),
]
