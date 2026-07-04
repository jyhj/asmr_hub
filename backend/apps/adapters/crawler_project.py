from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings

from apps.adapters.runner import run_command


class CrawlerProjectAdapter:
    def __init__(self, root: str | None = None) -> None:
        configured = root or settings.ASMR_HUB["crawler_project_root"]
        self.root = Path(configured)

    def health(self) -> dict[str, Any]:
        return {"root": str(self.root), "exists": self.root.exists(), "uv_lock_exists": (self.root / "uv.lock").exists()}

    def asmr_one_lookup(self, product_id: str) -> dict[str, Any]:
        command = ["uv", "run", "python", "main.py", "asmr-lookup", product_id, "--json"]
        return run_command(command, cwd=self.root, timeout=120).json()

    def asmr_one_manifest(self, product_id: str) -> dict[str, Any]:
        command = ["uv", "run", "python", "main.py", "asmr-manifest", product_id, "--json"]
        return run_command(command, cwd=self.root, timeout=180).json()

    def asmr_one_download_manifest(self, manifest_path: str, output_dir: str, limit: int | None = None) -> dict[str, Any]:
        command = ["uv", "run", "python", "main.py", "asmr-download-manifest", "--manifest", manifest_path, "--output-dir", output_dir, "--json"]
        if limit is not None:
            command.extend(["--limit", str(limit)])
        return run_command(command, cwd=self.root, timeout=3600).json()

    def north_plus_search(self, query: str, max_pages: int = 3, cookie_file: str | None = None) -> dict[str, Any]:
        command = ["uv", "run", "python", "main.py", "north-plus-search", query, "--max-results", str(max_pages), "--json"]
        if cookie_file:
            command.extend(["--cookie-file", cookie_file])
        return run_command(command, cwd=self.root, timeout=120).json()

    def north_plus_thread(self, url: str, cookie_file: str | None = None) -> dict[str, Any]:
        command = ["uv", "run", "python", "main.py", "north-plus-thread", url, "--json"]
        if cookie_file:
            command.extend(["--cookie-file", cookie_file])
        return run_command(command, cwd=self.root, timeout=120).json()
