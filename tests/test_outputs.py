#!/usr/bin/env python3
"""Behavioral verification for the Meridian retrieval incident task.

Verifier layout: only test.sh and test_outputs.py (no fixtures or sidecar modules).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path("/app")
OUTPUT = APP / "output"
INCIDENT = APP / "incident"

METRIC_KEYS = {"recall@10", "prompts_scored", "challenge_set"}
RCA_CODES = {"C1", "C2", "C3", "C4", "C5", "C6"}
RELOCATED_DOC = "cid_doc_0043"

INTEGRITY_HASHES = {
    "/catalog/content_registry.json": "24554ddb30aa5a66a0fabdc0d4912945592972c6299532288abcc4d96d0c460a",
    "/config/pipeline.toml": "6d624f853049a5829b14da945ab4d37e224463cd5efefd064508050acf7650ee",
    "/config/retrieval.toml": "144bafbe26a2083d6d9a200b8efcfae502f11fbe35100b166fdac6f09a3f1bbf",
    "/data/reference/challenge_sets/hs_v3/prompts.jsonl": "0522f259825285cc7f517c028a20f272c444c8e00304e666df3bf6594b372f95",
    "/data/reference/challenge_sets/hs_v3/relevance.jsonl": "ffdbc23549408f6765993cfd12a4574eabe01b3a84ff21d51114278bec901695",
    "/data/staging/bundles/kb_refresh_v2/records/cid_1e4d6c89.jsonl": "91cf831fa919a46eeaabf70a896531fddd2b7887dfe8b1065cb38f35a905f6bf",
    "/data/staging/bundles/kb_refresh_v2/records/cid_3b1d8a06.jsonl": "26c88e9c51ec61d9aa9476a58ef700850db2533607bad05c6f043db506744149",
    "/data/staging/bundles/kb_refresh_v2/records/cid_7a9c4e2f.jsonl": "15d4cc25f8a2ca0d5eabc488b2bffec54fd183cb585c178e51a56b071bacde31",
    "/data/staging/bundles/kb_refresh_v2/records/cid_8b0a5f33.jsonl": "da3ad330533ddd273f3e1ecc3f56d6c773c1e1c4137465ce055e1e198b9c4387",
    "/data/staging/bundles/kb_refresh_v2/records/cid_9f2c0b77.jsonl": "2782cf57f237e7315458d04df430da0bf605c39034c80924ba10bef5c0eea3b1",
    "/data/staging/bundles/kb_refresh_v2k/records/cid_4c2e9f01.jsonl": "dedce880be8b3590028db11bf1de36f7efb5a4f75b4d5ecb28a4e2c69abf3bb5",
    "/data/staging/bundles/kb_refresh_v2k/records/cid_a8f3e2b1.jsonl": "c31c7b49861f61b53ea22445acd62abcb9a4dc632f4b0216575c605ae9be9ef9",
    "/data/staging/bundles/kb_refresh_v2k/records/cid_doc_0043.md": "4dcf731a16812b8014fc7b41681ec77227e870fb70ecacec803ca1cde0d5bfd0",
    "/incident/config_delta.json": "a37eb22aa074d47c81c2a57cee30c519647646aa97d455e08ec151178d0a392f",
    "/incident/content_catalog_snapshot.json": "24554ddb30aa5a66a0fabdc0d4912945592972c6299532288abcc4d96d0c460a",
    "/incident/deploy_notes_excerpt.md": "588d8d948808a6b121d0d038986bb0108b720d340c2a3c1b5f05aa5eff4d15f9",
    "/incident/encoder_shift_report.json": "84b36295474ad91a4a35b25a6307440a2c0a6718564d9af7058e8da1167f40ff",
    "/incident/ingest_audit.log": "1d89eed2bc0360b3abb4e21ad3a7013f53ba5404e228fcf2f46e3ea4559be340",
    "/incident/offline_metrics_20260505.json": "e19f762dbac4d2ae4f4d8e423d284ea78d49d38b948fdc66af07d73620181d49",
    "/incident/offline_metrics_20260512.json": "dae6a34a72c3062ad6d3e93cf292fe5bfa88bfefdd69088699f9ab2feca81481",
    "/incident/prod_failure_exemplars.jsonl": "288799257ff7a55387f077b2d7536f35dff14a2addfbf1971b86862f854a6505",
    "/incident/prod_shadow_weekly.json": "159a01d3606182a8d7500ed3ca9cb88a45f9c0bd5ebb371f406955ef0d1972b0",
    "/incident/segment_stats.json": "3c433f9225e0454e8ed465359db7706929c2ffd7b4cc8fa13b5e11c47ec1f6d0",
    "/incident/service_timing_weekly.json": "06a3b380cf32745f10c7361e514815726000dffdb011574b7a717cfce7aaaecf",
    "/incident/taxonomy_handbook.md": "26ac21ab47e62e47dfbbeb2c04d7b9ddb6faef1d7498f8cc84a9d6f6b3056d19",
    "/incident/ticket.md": "b5d56e2b0d7c89e6523b02aee2da6e0a4dd76dbe02c9c496f1c5cdb7e890558d",
    "/incident/transfer_manifest.json": "315e1829e2d2d1e4533ec960cbb9b038b39d015144b10ae81b7a1d50dce8cea0",
    "/runbook.md": "6f3437f9e794c933374ea2bf709dad6c55ca3dc4afcbd796f69108b3b32d403b",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def score_pair(query: str, document: str) -> float:
    q = tokenize(query)
    d = tokenize(document)
    if not q or not d:
        return 0.0
    return len(q & d) / len(q)


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def load_catalog(path: Path) -> dict[str, dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_config(path: Path) -> dict:
    try:
        import tomllib
    except ModuleNotFoundError:
        import tomli as tomllib  # type: ignore
    return tomllib.loads(path.read_text(encoding="utf-8"))


def sync_bundle(app_root: Path, profile: str, workspace: Path, bundle_root: Path) -> None:
    if workspace.exists():
        for child in workspace.iterdir():
            if child.is_dir():
                for sub in child.rglob("*"):
                    if sub.is_file():
                        sub.unlink()
                for sub in sorted(child.rglob("*"), reverse=True):
                    if sub.is_dir():
                        sub.rmdir()
                child.rmdir()
            else:
                child.unlink()
    workspace.mkdir(parents=True, exist_ok=True)
    source = bundle_root / profile
    for sub in ("docs", "records"):
        src_dir = source / sub
        if not src_dir.exists():
            continue
        dst_dir = workspace / sub
        dst_dir.mkdir(parents=True, exist_ok=True)
        for item in sorted(src_dir.iterdir()):
            if item.is_file():
                (dst_dir / item.name).write_bytes(item.read_bytes())


def resolve_app_path(app_root: Path, value: str | Path) -> Path:
    text = str(value).replace("\\", "/")
    if text.startswith("/app/"):
        return app_root / text[len("/app/") :]
    return Path(value)


def build_index_from_bundle(
    app_root: Path,
    *,
    profile: str,
    documents_only: bool,
    catalog_path: Path | None = None,
    bundle_root: Path | None = None,
    workspace: Path | None = None,
) -> list[dict]:
    cfg_path = app_root / "config" / "pipeline.toml"
    cfg = load_config(cfg_path) if cfg_path.exists() else {}
    catalog_path = catalog_path or resolve_app_path(app_root, cfg.get("catalog_path", "catalog/content_registry.json"))
    bundle_root = bundle_root or resolve_app_path(app_root, cfg.get("bundle_root", "data/staging/bundles"))
    workspace = workspace or resolve_app_path(app_root, cfg.get("workspace", "workspace/current"))

    sync_bundle(app_root, profile, workspace, bundle_root)
    catalog = load_catalog(catalog_path)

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
            if documents_only and meta.get("kind") != "document":
                continue
            body = md_path.read_text(encoding="utf-8")
            title_line = body.splitlines()[0].lstrip("# ").strip() if body else content_id
            entries.append(
                {
                    "content_id": content_id,
                    "kind": meta.get("kind", "document"),
                    "title": title_line,
                    "body": body,
                }
            )
            seen.add(content_id)

    records_dir = workspace / "records"
    if records_dir.exists() and not documents_only:
        for jsonl_path in sorted(records_dir.glob("*.jsonl")):
            batch_id = jsonl_path.stem
            meta = catalog.get(batch_id, {})
            for line in jsonl_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                record = json.loads(line)
                payload = record.get("payload", {})
                utterance = payload.get("utterance", "")
                canonical = payload.get("canonical_doc_id", batch_id)
                entries.append(
                    {
                        "content_id": canonical,
                        "kind": meta.get("kind", "record_batch"),
                        "title": f"FAQ draft: {utterance[:48]} (auto-captured)",
                        "body": utterance,
                    }
                )
    return entries


def read_index(index_dir: Path) -> list[dict]:
    path = index_dir / "index.jsonl"
    if not path.exists():
        return []
    return load_jsonl(path)


def score_index(
    entries: list[dict],
    prompts_path: Path,
    relevance_path: Path,
    *,
    k: int = 10,
) -> dict:
    prompts = {row["prompt_id"]: row["body"] for row in load_jsonl(prompts_path)}
    relevance = {row["prompt_id"]: row["doc_ids"] for row in load_jsonl(relevance_path)}

    hits = 0
    total = 0
    for prompt_id, doc_ids in relevance.items():
        body = prompts[prompt_id]
        ranked = sorted(entries, key=lambda e: score_pair(body, e["body"]), reverse=True)
        top_ids = [e["content_id"] for e in ranked[:k]]
        total += 1
        if any(doc_id in top_ids for doc_id in doc_ids):
            hits += 1
    recall = hits / total if total else 0.0
    return {"recall@10": recall, "prompts_scored": total}


def hidden_prompt_bodies() -> list[str]:
    prompts_path = APP / "data/reference/challenge_sets/hs_v3/prompts.jsonl"
    rows = [json.loads(line) for line in prompts_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = []
    for row in rows:
        digest = hashlib.sha256(row["prompt_id"].encode("utf-8")).hexdigest()
        if int(digest[:2], 16) % 3 == 0:
            selected.append(row["body"])
    assert selected
    return selected


def metric_citations(reason: str) -> bool:
    lowered = reason.lower()
    tokens = ("recall@10", "recall", "p95", "fallback", "helpfulness", "0.", "1.", "2.", "3.", "4.")
    return any(token in lowered for token in tokens)


def workspace_document_ids(workspace: Path, catalog: dict) -> set[str]:
    expected: set[str] = set()
    for subdir in ("docs", "records"):
        folder = workspace / subdir
        if not folder.exists():
            continue
        for md_path in folder.glob("*.md"):
            content_id = md_path.stem
            if catalog.get(content_id, {}).get("kind") == "document":
                expected.add(content_id)
    return expected


def test_environment_snapshot_unchanged():
    for rel, digest in INTEGRITY_HASHES.items():
        path = APP / rel.lstrip("/")
        assert path.exists(), f"Missing {path}"
        assert sha256_file(path) == digest, f"Modified {path}"


def test_deliverable_outputs_exist():
    assert (OUTPUT / "rca.json").exists()
    assert (OUTPUT / "scoring_report.json").exists()
    assert (OUTPUT / "index" / "index.jsonl").exists()
    assert (OUTPUT / "patch_summary.md").exists()


def test_rca_schema_valid():
    rca = load_json(OUTPUT / "rca.json")
    assert rca["primary_cause_code"] in RCA_CODES
    assert isinstance(rca["summary"], str) and rca["summary"].strip()
    assert isinstance(rca["evidence_artifacts"], list) and rca["evidence_artifacts"]
    assert isinstance(rca["rejected_causes"], list) and len(rca["rejected_causes"]) >= 2
    assert isinstance(rca["fix_summary"], str) and rca["fix_summary"].strip()
    assert rca["confidence"] in {"low", "medium", "high"}


def test_rca_taxonomy_assignment():
    rca = load_json(OUTPUT / "rca.json")
    assert rca["primary_cause_code"] == "C4"


def test_rejected_causes_schema():
    rca = load_json(OUTPUT / "rca.json")
    codes = {item["code"] for item in rca["rejected_causes"]}
    assert len(codes) >= 2
    assert "C1" in codes
    for item in rca["rejected_causes"]:
        assert item["code"] in RCA_CODES
        assert item["reason"].strip()


def test_rejection_reasons_cite_metrics():
    rca = load_json(OUTPUT / "rca.json")
    assert any(metric_citations(item["reason"]) for item in rca["rejected_causes"])


def test_evidence_artifact_diversity():
    rca = load_json(OUTPUT / "rca.json")
    classes = set()
    for rel in rca["evidence_artifacts"]:
        path = Path(rel)
        if not path.is_absolute():
            path = APP / rel
        assert path.exists(), rel
        if "incident" in path.parts:
            classes.add("incident")
        elif "catalog" in path.parts:
            classes.add("catalog")
        elif "data" in path.parts:
            classes.add("data")
        elif "config" in path.parts:
            classes.add("config")
    assert len(classes) >= 3


def test_eval_prompts_not_indexed():
    entries = read_index(OUTPUT / "index")
    bodies = hidden_prompt_bodies()
    joined = "\n".join(entry.get("body", "") for entry in entries).lower()
    for body in bodies:
        assert body.lower().strip() not in joined


def test_index_corpus_alignment():
    catalog = load_json(APP / "catalog/content_registry.json")
    workspace = APP / "workspace/current"
    expected_ids = workspace_document_ids(workspace, catalog)
    entries = [
        json.loads(line)
        for line in (OUTPUT / "index/index.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    indexed_ids = {entry["content_id"] for entry in entries}
    assert indexed_ids == expected_ids
    for content_id, meta in catalog.items():
        if meta.get("kind") == "record_batch":
            assert content_id not in indexed_ids


def test_scoring_report_matches_oracle():
    expected = build_index_from_bundle(APP, profile="kb_refresh_v2", documents_only=True)
    target = score_index(
        expected,
        APP / "data/reference/challenge_sets/hs_v3/prompts.jsonl",
        APP / "data/reference/challenge_sets/hs_v3/relevance.jsonl",
    )
    report = load_json(OUTPUT / "scoring_report.json")
    assert abs(report["recall@10"] - target["recall@10"]) <= 0.05


def test_recall_drops_post_refresh():
    after = load_json(INCIDENT / "offline_metrics_20260512.json")
    report = load_json(OUTPUT / "scoring_report.json")
    assert report["recall@10"] < after["recall@10"] - 0.05


def test_recall_near_baseline():
    before = load_json(INCIDENT / "offline_metrics_20260505.json")
    report = load_json(OUTPUT / "scoring_report.json")
    assert abs(report["recall@10"] - before["recall@10"]) <= 0.08


def test_exemplar_top_hit_kind():
    entries = read_index(OUTPUT / "index")
    catalog = load_catalog(APP / "catalog/content_registry.json")
    exemplars = [
        json.loads(line)
        for line in (INCIDENT / "prod_failure_exemplars.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for row in exemplars:
        ranked = sorted(
            entries,
            key=lambda entry: score_pair(row["user_request"], entry["body"]),
            reverse=True,
        )
        assert ranked
        top = ranked[0]
        assert catalog[top["content_id"]]["kind"] == "document"


def test_staging_profile_recall_band():
    entries = build_index_from_bundle(
        APP,
        profile="kb_refresh_v2k",
        documents_only=True,
        catalog_path=APP / "catalog/content_registry.json",
        bundle_root=APP / "data/staging/bundles",
        workspace=APP / "workspace/profile_variant_k",
    )
    report = score_index(
        entries,
        APP / "data/reference/challenge_sets/hs_v3/prompts.jsonl",
        APP / "data/reference/challenge_sets/hs_v3/relevance.jsonl",
    )
    before = load_json(INCIDENT / "offline_metrics_20260505.json")
    assert abs(report["recall@10"] - before["recall@10"]) <= 0.08


def test_repeat_build_stable():
    first = sha256_file(OUTPUT / "index/index.jsonl")
    subprocess.run([sys.executable, str(APP / "tools/sync_bundle.py")], check=True)
    subprocess.run([sys.executable, str(APP / "tools/build_index.py")], check=True)
    second = sha256_file(OUTPUT / "index/index.jsonl")
    assert first == second


def test_index_entry_count():
    entries = [
        json.loads(line)
        for line in (OUTPUT / "index/index.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(entries) >= 20


def test_scoring_report_fields():
    report = load_json(OUTPUT / "scoring_report.json")
    assert set(report.keys()) >= {"recall@10", "prompts_scored"}
    assert report["prompts_scored"] >= 20


def test_document_id_spread():
    entries = read_index(OUTPUT / "index")
    doc_ids = {entry["content_id"] for entry in entries if entry["content_id"].startswith("cid_doc_")}
    assert len(doc_ids) >= 10


def test_staging_profile_reindex():
    catalog = load_json(APP / "catalog/content_registry.json")
    subprocess.run(
        [sys.executable, str(APP / "tools/sync_bundle.py"), "--profile", "kb_refresh_v2k"],
        check=True,
    )
    workspace = APP / "workspace/current"
    expected_ids = workspace_document_ids(workspace, catalog)
    assert RELOCATED_DOC in expected_ids
    subprocess.run([sys.executable, str(APP / "tools/build_index.py")], check=True)
    entries = [
        json.loads(line)
        for line in (OUTPUT / "index/index.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    indexed_ids = {entry["content_id"] for entry in entries}
    assert indexed_ids == expected_ids
    relocated_body = (workspace / "records" / f"{RELOCATED_DOC}.md").read_text(encoding="utf-8")
    relocated_entries = [entry for entry in entries if entry["content_id"] == RELOCATED_DOC]
    assert len(relocated_entries) == 1
    assert relocated_entries[0]["body"] == relocated_body
    for content_id, meta in catalog.items():
        if meta.get("kind") == "record_batch":
            assert content_id not in indexed_ids
