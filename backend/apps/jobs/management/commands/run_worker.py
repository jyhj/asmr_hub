from __future__ import annotations

import time

from django.core.management.base import BaseCommand

from apps.jobs.worker import run_next_job


class Command(BaseCommand):
    help = "Run queued ASMR Hub jobs."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run at most one queued job and exit.")
        parser.add_argument("--sleep", type=float, default=2.0, help="Idle sleep seconds.")

    def handle(self, *args, **options):
        once = bool(options["once"])
        sleep_seconds = float(options["sleep"])
        while True:
            job = run_next_job()
            if job is not None:
                self.stdout.write(f"ran job #{job.id}: {job.status}")
            elif once:
                self.stdout.write("no queued jobs")
            if once:
                return
            if job is None:
                time.sleep(sleep_seconds)
