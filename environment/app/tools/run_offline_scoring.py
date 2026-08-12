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
