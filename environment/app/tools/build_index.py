#!/usr/bin/env python3
"""Build hybrid search index from catalog entries and workspace files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore

INDEX_ORIGINS = ["authoring", "warehouse_feed"]


def load_config(path: Path) -> dict:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def load_catalog(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def read_markdown(workspace: Path, content_id: str) -> str | None:
    for subdir in ("docs", "records"):
        path = workspace / subdir / f"{content_id}.md"
        if path.exists():
            return path.read_text(encoding="utf-8")
    return None


def collect_entries(workspace: Path, catalog: dict[str, dict], index_origins: list[str]) -> list[dict]:
    entries: list[dict] = []
    for content_id in sorted(catalog):
        meta = catalog[content_id]
        if meta.get("origin") not in index_origins:
            continue
        family = meta.get("record_family")
        if family == "markdown":
            body = read_markdown(workspace, content_id)
            if not body:
                continue
            title = body.splitlines()[0].lstrip("# ").strip() if body else content_id
            entries.append(
                {
                    "content_id": content_id,
                    "kind": meta.get("kind", "document"),
                    "title": title,
                    "body": body,
                }
            )
            continue
        if family != "rollup":
            continue
        batch_path = workspace / "records" / f"{content_id}.jsonl"
        if not batch_path.exists():
            continue
        for line in batch_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            payload = record.get("payload", {})
            utterance = payload.get("utterance", "")
            target_id = payload.get("canonical_doc_id", content_id)
            entries.append(
                {
                    "content_id": target_id,
                    "kind": "rollup",
                    "title": f"FAQ draft: {utterance[:48]} (auto-captured)",
                    "body": utterance,
                }
            )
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
    entries = collect_entries(workspace, catalog, INDEX_ORIGINS)
    write_index(entries, output_dir)
    print(f"indexed entries={len(entries)} output={output_dir}")


if __name__ == "__main__":
    main()
