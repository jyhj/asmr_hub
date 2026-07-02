from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings


class WhisperXAdapter:
    def __init__(self, root: str | None = None) -> None:
        configured = root or settings.ASMR_HUB["whisperx_project_root"]
        self.root = Path(configured)

    def health(self) -> dict[str, Any]:
        return {"root": str(self.root), "exists": self.root.exists(), "headless_cli": False}

    def transcribe_translate(self, input_path: str, output_dir: str) -> dict[str, Any]:
        return {
            "status": "manual_manifest_required",
            "input_path": input_path,
            "output_dir": output_dir,
        }
