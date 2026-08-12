#!/usr/bin/env python3
"""Local verification of the fixed retrieval pipeline."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "environment" / "app"
LOCAL_CFG = APP / "config" / "pipeline.local.toml"


def rel(path: str) -> str:
    return path.replace("/app/", "")


def load_config() -> None:
    mapping = {
        "sync_profile = \"kb_refresh_v2\"": "sync_profile = \"kb_refresh_v2\"",
        'bundle_root = "/app/data/staging/bundles"': f'bundle_root = "{(APP / "data/staging/bundles").as_posix()}"',
        'workspace = "/app/workspace/current"': f'workspace = "{(APP / "workspace/current").as_posix()}"',
        'catalog_path = "/app/catalog/content_registry.json"': f'catalog_path = "{(APP / "catalog/content_registry.json").as_posix()}"',
        'index_output = "/app/output/index"': f'index_output = "{(APP / "output/index").as_posix()}"',
        'reference_prompts = "/app/data/reference/challenge_sets/hs_v3/prompts.jsonl"': f'reference_prompts = "{(APP / "data/reference/challenge_sets/hs_v3/prompts.jsonl").as_posix()}"',
        'reference_relevance = "/app/data/reference/challenge_sets/hs_v3/relevance.jsonl"': f'reference_relevance = "{(APP / "data/reference/challenge_sets/hs_v3/relevance.jsonl").as_posix()}"',
    }
    text = (APP / "config" / "pipeline.toml").read_text(encoding="utf-8")
    for old, new in mapping.items():
        text = text.replace(old, new)
    LOCAL_CFG.write_text(text, encoding="utf-8")


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def score_pair(query: str, document: str) -> float:
    q, d = tokenize(query), tokenize(document)
    return len(q & d) / len(q) if q and d else 0.0


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def sync_bundle(profile: str) -> Path:
    import tomllib

    cfg = tomllib.loads(LOCAL_CFG.read_text(encoding="utf-8"))
    bundle_root = Path(cfg["bundle_root"])
    workspace = Path(cfg["workspace"])
    source = bundle_root / profile
    if workspace.exists():
        shutil.rmtree(workspace)
    workspace.mkdir(parents=True, exist_ok=True)
    for sub in ("docs", "records"):
        src = source / sub
        if src.exists():
            shutil.copytree(src, workspace / sub)
    return workspace


def build_index_documents_only(workspace: Path) -> list[dict]:
    catalog = json.loads((APP / "catalog" / "content_registry.json").read_text(encoding="utf-8"))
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
            if meta.get("kind") != "document":
                continue
            body = md_path.read_text(encoding="utf-8")
            title = body.splitlines()[0].lstrip("# ").strip() if body else content_id
            entries.append({"content_id": content_id, "kind": "document", "title": title, "body": body})
            seen.add(content_id)
    return entries


def score_index(entries: list[dict]) -> dict:
    import tomllib

    cfg = tomllib.loads(LOCAL_CFG.read_text(encoding="utf-8"))
    prompts = {row["prompt_id"]: row["body"] for row in load_jsonl(Path(cfg["reference_prompts"]))}
    relevance = {row["prompt_id"]: row["doc_ids"] for row in load_jsonl(Path(cfg["reference_relevance"]))}
    hits = total = 0
    for prompt_id, doc_ids in relevance.items():
        body = prompts[prompt_id]
        ranked = sorted(entries, key=lambda e: score_pair(body, e["body"]), reverse=True)
        top_ids = [e["content_id"] for e in ranked[:10]]
        total += 1
        if any(doc_id in top_ids for doc_id in doc_ids):
            hits += 1
    return {"recall@10": round(hits / total, 4) if total else 0.0, "prompts_scored": total}


def main() -> None:
    load_config()
    workspace = sync_bundle("kb_refresh_v2")
    entries = build_index_documents_only(workspace)
    report = score_index(entries)
    before = json.loads((APP / "incident" / "offline_metrics_20260505.json").read_text())
    after = json.loads((APP / "incident" / "offline_metrics_20260512.json").read_text())
    print(json.dumps({"fixed_recall@10": report["recall@10"], "baseline_20260505": before["recall@10"], "broken_20260512": after["recall@10"], "indexed_documents": len(entries), "prompts_scored": report["prompts_scored"]}, indent=2))


if __name__ == "__main__":
    main()
