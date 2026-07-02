from __future__ import annotations

from rest_framework import generics

from apps.jobs.models import Job
from apps.jobs.serializers import JobSerializer


class JobListView(generics.ListAPIView):
    queryset = Job.objects.all()[:200]
    serializer_class = JobSerializer


class JobDetailView(generics.RetrieveAPIView):
    queryset = Job.objects.all()
    serializer_class = JobSerializer
