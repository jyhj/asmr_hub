from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings

from apps.adapters.runner import run_command


class WhisperXAdapter:
    def __init__(self, root: str | None = None) -> None:
        configured = root or settings.ASMR_HUB["whisperx_project_root"]
        self.root = Path(configured)
        self.python = self.root / ".venv" / "Scripts" / "python.exe"

    def health(self) -> dict[str, Any]:
        return {
            "root": str(self.root),
            "exists": self.root.exists(),
            "python": str(self.python),
            "python_exists": self.python.exists(),
            "headless_cli": (self.root / "src" / "whisperx_pro" / "headless.py").exists(),
        }

    def transcribe_translate(
        self,
        input_path: str,
        output_dir: str,
        *,
        language: str = "ja",
        translate_to: str = "zh",
        formats: list[str] | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        command = [
            str(self.python),
            "-m",
            "whisperx_pro",
            "asmr-headless",
            "--input",
            input_path,
            "--output-dir",
            output_dir,
            "--language",
            language,
            "--translate-to",
            translate_to,
            "--formats",
            ",".join(formats or ["txt", "srt", "json"]),
            "--json",
        ]
        if translate_to:
            command.append("--enable-translation")
        if dry_run:
            command.append("--dry-run")
        return run_command(command, cwd=self.root, timeout=24 * 3600).json()
