from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings

from apps.adapters.runner import run_command


class AnimeBackupAdapter:
    def __init__(self, root: str | None = None) -> None:
        configured = root or settings.ASMR_HUB["anime_backup_root"]
        self.root = Path(configured)
        self.python = self.root / ".venv" / "Scripts" / "python.exe"

    def health(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "exists": self.root.exists(),
            "python": str(self.python),
            "python_exists": self.python.exists(),
        }

    def dlsite_lookup(self, product_id: str) -> dict[str, Any]:
        command = [
            str(self.python),
            "-m",
            "anime_backup.cli",
            "metadata",
            "dlsite",
            "--product-id",
            product_id,
            "--json",
        ]
        return run_command(command, cwd=self.root, timeout=120).json()

    def remote_asmr_plan(
        self,
        *,
        listing: str | None,
        output_dir: str,
        remote_root: str = "/同人ASMR",
        include_non_asmr: bool = False,
        limit: int | None = None,
        workers: int = 20,
    ) -> dict[str, Any]:
        command = [
            str(self.python),
            "-m",
            "anime_backup.cli",
            "organize",
            "remote-asmr-plan",
            "--output-dir",
            output_dir,
            "--remote-root",
            remote_root,
            "--workers",
            str(workers),
            "--json",
        ]
        if listing:
            command.extend(["--listing", listing])
        if limit is not None:
            command.extend(["--limit", str(limit)])
        if include_non_asmr:
            command.append("--include-non-asmr")
        return run_command(command, cwd=self.root, timeout=3600).json()

    def remote_asmr_apply(
        self,
        *,
        plan_path: str,
        output_dir: str,
        execute: bool = False,
        limit: int | None = None,
    ) -> dict[str, Any]:
        command = [
            str(self.python),
            "-m",
            "anime_backup.cli",
            "organize",
            "remote-asmr-apply",
            "--plan",
            plan_path,
            "--output-dir",
            output_dir,
            "--json",
        ]
        if execute:
            command.append("--execute")
        if limit is not None:
            command.extend(["--limit", str(limit)])
        return run_command(command, cwd=self.root, timeout=3600).json()
