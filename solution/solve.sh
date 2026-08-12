#!/bin/bash
# Do NOT use set -e or set -euo pipefail as it may break harbor checks

cat > /app/tools/sync_bundle.py <<'ORACLE_SYNC_BUNDLE_EOF'
#!/usr/bin/env python3
"""Copy bundle from staging into workspace."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def sync(profile: str, config_path: Path) -> Path:
    cfg = load_config(config_path)
    bundle_root = Path(cfg["bundle_root"])
    workspace = Path(cfg["workspace"])
    source = bundle_root / profile
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    for sub in ("docs", "records"):
        src = source / sub
        if not src.exists():
            continue
        dst = workspace / sub
        shutil.copytree(src, dst)
    return workspace


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("/app/config/pipeline.toml"))
    parser.add_argument("--profile", type=str, default=None)
    args = parser.parse_args()
    cfg = load_config(args.config)
    profile = args.profile or cfg["sync_profile"]
    target = sync(profile, args.config)
    print(f"synced profile={profile} workspace={target}")


if __name__ == "__main__":
    main()
ORACLE_SYNC_BUNDLE_EOF

cat > /app/tools/build_index.py <<'ORACLE_BUILD_INDEX_EOF'
#!/usr/bin/env python3
"""Build search index using catalog kinds."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore

ALLOWED_KIND = "document"


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def load_catalog(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def append_document_entry(
    entries: list[dict],
    *,
    content_id: str,
    meta: dict,
    body: str,
) -> None:
    if meta.get("kind") != ALLOWED_KIND:
        return
    title = body.splitlines()[0].lstrip("# ").strip() if body else content_id
    entries.append(
        {
            "content_id": content_id,
            "kind": meta.get("kind", ALLOWED_KIND),
            "title": title,
            "body": body,
        }
    )


def collect_entries(workspace: Path, catalog: dict[str, dict]) -> list[dict]:
    entries: list[dict] = []
    seen: set[str] = set()
    for subdir in ("docs", "records"):
        source = workspace / subdir
        if not source.exists():
            continue
        for md_path in sorted(source.glob("*.md")):
            content_id = md_path.stem
            if content_id in seen:
                continue
            meta = catalog.get(content_id, {})
            body = md_path.read_text(encoding="utf-8")
            before = len(entries)
            append_document_entry(entries, content_id=content_id, meta=meta, body=body)
            if len(entries) > before:
                seen.add(content_id)
    return entries


def write_index(entries: list[dict], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "index.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for entry in entries:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("/app/config/pipeline.toml"))
    args = parser.parse_args()
    cfg = load_config(args.config)
    workspace = Path(cfg["workspace"])
    catalog = load_catalog(Path(cfg["catalog_path"]))
    output_dir = Path(cfg["index_output"])
    entries = collect_entries(workspace, catalog)
    write_index(entries, output_dir)
    print(f"indexed entries={len(entries)} output={output_dir}")


if __name__ == "__main__":
    main()
ORACLE_BUILD_INDEX_EOF

cat > /app/tools/run_offline_scoring.py <<'ORACLE_RUN_OFFLINE_SCORING_EOF'
#!/usr/bin/env python3
"""Run offline recall scoring against a built index."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def score_pair(prompt_text: str, document: str) -> float:
    q = tokenize(prompt_text)
    d = tokenize(document)
    if not q or not d:
        return 0.0
    return len(q & d) / len(q)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=Path("/app/config/pipeline.toml"))
    parser.add_argument("--output", type=Path, default=Path("/app/output/scoring_report.json"))
    args = parser.parse_args()
    cfg = load_config(args.config)
    index_dir = Path(cfg["index_output"])
    prompts = {row["prompt_id"]: row["body"] for row in load_jsonl(Path(cfg["reference_prompts"]))}
    relevance = {row["prompt_id"]: row["doc_ids"] for row in load_jsonl(Path(cfg["reference_relevance"]))}
    entries = load_jsonl(index_dir / "index.jsonl")

    hits = 0
    total = 0
    for prompt_id, doc_ids in relevance.items():
        body = prompts[prompt_id]
        ranked = sorted(entries, key=lambda e: score_pair(body, e["body"]), reverse=True)
        top_ids = [e["content_id"] for e in ranked[:10]]
        total += 1
        if any(doc_id in top_ids for doc_id in doc_ids):
            hits += 1
    recall = hits / total if total else 0.0
    report = {
        "challenge_set": "hs_v3",
        "recall@10": round(recall, 4),
        "prompts_scored": total,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
ORACLE_RUN_OFFLINE_SCORING_EOF

python /app/tools/sync_bundle.py
python /app/tools/build_index.py
python /app/tools/run_offline_scoring.py

python - <<'PY'
import json
from pathlib import Path

rca = {
    "primary_cause_code": "C4",
    "summary": "Refresh profile v2 indexed non-document catalog entries, inflating offline recall while shadow quality fell.",
    "evidence_artifacts": [
        "incident/offline_metrics_20260512.json",
        "incident/config_delta.json",
        "catalog/content_registry.json",
        "incident/ingest_audit.log",
        "data/reference/challenge_sets/hs_v3/prompts.jsonl",
    ],
    "rejected_causes": [
        {
            "code": "C1",
            "reason": "offline recall@10 increased after encoder bump; encoder shift alone cannot explain higher recall.",
        },
        {
            "code": "C3",
            "reason": "service_timing_weekly.json shows stable p95_ms and fallback_rate.",
        },
    ],
    "fix_summary": "Restrict indexing to catalog document kinds and rebuild.",
    "confidence": "high",
}
out = Path("/app/output")
out.mkdir(parents=True, exist_ok=True)
(out / "rca.json").write_text(json.dumps(rca, indent=2) + "\n", encoding="utf-8")
(out / "patch_summary.md").write_text(
    "# Patch summary\n\nRestricted index ingest to catalog document kinds and rebuilt the index.\n",
    encoding="utf-8",
)
PY
