from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from apps.baidu.models import OrganizeApplyResult, OrganizePlan, OrganizePlanItem


def import_remote_plan(result: dict[str, Any]) -> OrganizePlan:
    files = result.get("files") if isinstance(result.get("files"), dict) else {}
    jsonl_path = Path(str(files.get("jsonl") or ""))
    if not jsonl_path.exists():
        raise RuntimeError(f"remote plan jsonl not found: {jsonl_path}")

    plan = OrganizePlan.objects.create(
        scope="baidu_remote",
        remote_root=str(result.get("remote_root") or "/同人ASMR"),
        dry_run=True,
        include_non_asmr=bool(result.get("include_non_asmr")),
        status="planned",
        summary_json=result,
    )
    items = [_plan_item(plan, row) for row in _read_jsonl(jsonl_path)]
    OrganizePlanItem.objects.bulk_create(items, batch_size=500)
    return plan


def import_apply_results(plan: OrganizePlan, result: dict[str, Any]) -> int:
    files = result.get("files") if isinstance(result.get("files"), dict) else {}
    results_path = Path(str(files.get("results") or ""))
    if not results_path.exists():
        return 0
    rows = _read_jsonl(results_path)
    items = [
        OrganizeApplyResult(
            plan=plan,
            status=str(row.get("status") or "unknown"),
            source_path=str(row.get("source_path") or ""),
            target_path=str(row.get("target_path") or ""),
            error=str(row.get("error") or row.get("errmsg") or ""),
            raw_json=row,
        )
        for row in rows
    ]
    OrganizeApplyResult.objects.bulk_create(items, batch_size=500)
    return len(items)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _plan_item(plan: OrganizePlan, row: dict[str, Any]) -> OrganizePlanItem:
    return OrganizePlanItem(
        plan=plan,
        source_path=str(row.get("source_path") or ""),
        target_path=str(row.get("target_path") or ""),
        action=str(row.get("plan_action") or "review"),
        reason=str(row.get("review_reason") or ""),
        product_id=str(row.get("source_id") or row.get("primary_id") or ""),
        maker=str(row.get("maker") or ""),
        title=str(row.get("title") or ""),
        release_date=str(row.get("release_date") or ""),
        conflict_key=str(row.get("target_path") or ""),
        metadata_json=row,
    )
