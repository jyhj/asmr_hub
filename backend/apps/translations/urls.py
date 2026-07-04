from __future__ import annotations

from django.urls import path

from apps.translations import views

urlpatterns = [
    path("", views.TranslationTaskListView.as_view()),
    path("create/", views.create_translation_task),
    path("<int:pk>/", views.TranslationTaskDetailView.as_view()),
    path("<int:pk>/retry/", views.retry_translation_task),
]
