from __future__ import annotations

from pathlib import Path
from typing import Any

from django.conf import settings


class CrawlerProjectAdapter:
    def __init__(self, root: str | None = None) -> None:
        configured = root or settings.ASMR_HUB["crawler_project_root"]
        self.root = Path(configured)

    def health(self) -> dict[str, Any]:
        return {"root": str(self.root), "exists": self.root.exists()}

    def asmr_one_lookup(self, product_id: str) -> dict[str, Any]:
        return {"status": "not_implemented", "product_id": product_id}

    def north_plus_search(self, query: str, max_pages: int = 3) -> dict[str, Any]:
        return {"status": "not_implemented", "query": query, "max_pages": max_pages}
