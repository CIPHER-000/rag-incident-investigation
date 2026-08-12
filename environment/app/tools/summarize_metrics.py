#!/usr/bin/env python3
"""Aggregate offline metric snapshots."""

from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    incident = Path("/app/incident")
    before = json.loads((incident / "offline_metrics_20260505.json").read_text(encoding="utf-8"))
    after = json.loads((incident / "offline_metrics_20260512.json").read_text(encoding="utf-8"))
    summary = {
        "before_recall": before.get("recall@10"),
        "after_recall": after.get("recall@10"),
    }
    out = Path("/app/output/metrics_summary.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
