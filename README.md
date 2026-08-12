# RAG Incident Investigation

An agent evaluation task built around a realistic retrieval pipeline incident. The scenario models what happens when offline RAG metrics improve while production search quality degrades — a failure mode that standard text-generation benchmarks do not capture.

**Author:** Henry Giwa  
**Category:** ML engineering / incident response / retrieval diagnostics

---

## Overview

Meridian Docs Search runs a knowledge-base refresh pipeline: sync staging bundles, build a search index, and score retrieval quality offline before promoting to production. After the 2026-05-12 KB refresh, offline `recall@10` jumped from **0.54 → 0.83**, but production shadow helpfulness dropped from **4.2 → 3.1**.

Your job is to investigate the incident artifacts, identify the root cause, patch the broken tooling, rebuild the index, rerun offline scoring, and document findings — without replacing the platform.

This repository contains:

- A self-contained synthetic incident environment (Docker)
- Incomplete pipeline tooling with a deliberate indexing bug
- A reference solution and behavioral test suite
- Benchmark metadata (`task.toml`, `instruction.md`) for agent evaluation

---

## Why this problem matters

Production RAG systems fail in ways that surface only when you cross-check **offline retrieval metrics**, **catalog semantics**, and **live user outcomes**. A model or pipeline change can inflate benchmark recall by indexing the wrong corpus while real users receive FAQ draft snippets instead of authoritative documents.

This task evaluates capabilities that matter for frontier LLM reliability work:

| Capability | What the task tests |
|---|---|
| Multi-artifact reasoning | Correlating metrics, ingest logs, catalog metadata, and production exemplars |
| Hypothesis rejection | Ruling out plausible causes (encoder drift, latency) with metric evidence |
| Systems debugging | Tracing a bug through sync → index → score pipeline code |
| Correctness under constraints | Fixing tooling without modifying read-only incident or reference data |
| Deterministic rebuild | Producing stable index output across repeated runs |

Ordinary text-generation benchmarks cannot detect whether an agent correctly distinguishes **catalog `kind: document`** from **`kind: record_batch`**, or whether it understands that inflated recall comes from indexing warehouse rollup utterances rather than authored guides.

---

## Problem definition

### Plain language

After a KB refresh, the search team sees better offline scores but worse real user experience. Something in the refresh pipeline indexed content that should not be searchable. Investigate, fix the indexer, prove the fix with metrics, and write an RCA.

### Technical definition

Given:

- Incident artifacts under `/app/incident/` (metrics, logs, exemplars, taxonomy)
- A content registry at `/app/catalog/content_registry.json`
- Staging bundles at `/app/data/staging/bundles/{profile}/`
- Pipeline tools: `sync_bundle.py`, `build_index.py`, `run_offline_scoring.py`

Produce under `/app/output/`:

| Output | Description |
|---|---|
| `rca.json` | Root cause analysis with taxonomy code C1–C6 |
| `scoring_report.json` | Post-fix offline recall metrics |
| `index/index.jsonl` | Rebuilt search index |
| `patch_summary.md` | Brief team summary |

**Root cause (ground truth):** The broken `build_index.py` indexes all catalog entries with `origin` in `["authoring", "warehouse_feed"]`, including `record_batch` rollup files. These auto-captured FAQ utterances lexically overlap with challenge-set prompts, inflating offline recall while returning wrong content types in production.

**Fix:** Restrict indexing to catalog entries with `kind == "document"`.

---

## System architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        Incident artifacts (/app/incident/)              │
│  ticket.md · metrics JSON · ingest_audit.log · prod exemplars · taxonomy│
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ human / agent reads
                                ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     Content registry (/app/catalog/)                    │
│         Maps content_id → kind, record_family, origin, checksums        │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        ▼                       ▼                       ▼
┌───────────────┐     ┌─────────────────┐     ┌─────────────────────────┐
│ Staging       │     │ sync_bundle.py  │     │ Reference challenge set │
│ bundles       │────▶│ copies profile  │     │ hs_v3 prompts +         │
│ kb_refresh_v* │     │ → workspace/    │     │ relevance labels        │
└───────────────┘     └────────┬────────┘     └────────────┬────────────┘
                               │                           │
                               ▼                           │
                      ┌─────────────────┐                  │
                      │ build_index.py  │                  │
                      │ reads workspace │                  │
                      │ + catalog       │                  │
                      └────────┬────────┘                  │
                               │                           │
                               ▼                           ▼
                      ┌─────────────────┐     ┌─────────────────────────┐
                      │ index.jsonl     │────▶│ run_offline_scoring.py  │
                      │ (search corpus) │     │ recall@10 vs hs_v3      │
                      └─────────────────┘     └────────────┬────────────┘
                                                           │
                                                           ▼
                                              ┌─────────────────────────┐
                                              │ scoring_report.json     │
                                              │ + rca.json (agent output│
                                              └─────────────────────────┘
```

### Data flow

1. **Sync** — `sync_bundle.py` copies a staging profile (`kb_refresh_v2` by default) into `workspace/current/{docs,records}/`.
2. **Index** — `build_index.py` walks workspace files and catalog metadata to produce `index/index.jsonl`.
3. **Score** — `run_offline_scoring.py` ranks index entries against 24 held-out prompts using lexical token overlap, computing `recall@10`.

---

## Core engineering challenges

1. **Misleading metrics** — Offline recall improved after the refresh. The agent must recognize that higher recall paired with falling production helpfulness indicates a corpus scope problem, not a model improvement.

2. **Catalog-driven indexing** — The indexer must respect `kind` and `record_family` fields. The bug indexes `rollup` record batches whose utterances mimic document phrasing.

3. **Hypothesis disambiguation** — The ticket suggests encoder drift (C1). Evidence must come from `encoder_shift_report.json` (small cosine shift), stable `service_timing_weekly.json` (C3), and the ingest audit showing record batches were indexed.

4. **Corpus alignment** — The rebuilt index must contain exactly the document IDs present in the workspace — no record batches, no eval prompts.

5. **Determinism** — Repeated sync + build must produce byte-identical `index.jsonl`.

6. **Alternate profile support** — The fix must work for `kb_refresh_v2k`, where document `cid_doc_0043` is relocated from `docs/` to `records/`.

---

## Evaluation / benchmark

### What is evaluated

The pytest suite (`tests/test_outputs.py`) performs **behavioral verification**:

| Test area | Checks |
|---|---|
| Environment integrity | SHA-256 hashes of read-only incident, config, catalog, and reference files |
| Deliverables | `rca.json`, `scoring_report.json`, `index/index.jsonl`, `patch_summary.md` exist |
| RCA schema | Valid taxonomy code, ≥3 evidence artifacts spanning incident/catalog/config/data, ≥2 rejected causes with metric citations |
| Root cause | Primary cause must be **C4** (staging ingest scope mismatch) |
| Index scope | Indexed IDs == workspace documents; no `record_batch` IDs |
| Recall band | Post-fix recall within ±0.08 of baseline (0.5417), and >0.05 below broken metric (0.8333) |
| Production exemplars | Top hit for each failure exemplar must be `kind: document` |
| Determinism | Re-running sync + build yields identical index hash |
| Profile variant | `kb_refresh_v2k` sync indexes relocated `cid_doc_0043` from records |

### Scoring function

Offline scoring uses **lexical token overlap**:

```python
score(query, doc) = |tokens(query) ∩ tokens(doc)| / |tokens(query)|
```

Recall@10 = fraction of labeled prompts where at least one relevant doc ID appears in the top 10 ranked entries.

### Known metrics (from incident artifacts)

| Snapshot | recall@10 | Notes |
|---|---|---|
| 2026-05-05 (baseline) | 0.5417 | Pre-refresh, documents only |
| 2026-05-12 (broken) | 0.8333 | Post-refresh, record batches indexed |
| Post-fix (expected) | ~0.5417 | Matches baseline within ±0.08 |

Production shadow helpfulness: 4.2 → 3.1 (weeks 2026-W18 → 2026-W19).

### Limitations

- Scoring is lexical, not embedding-based — intentionally simple and deterministic.
- The incident is synthetic; artifacts are designed for diagnostic reasoning, not production telemetry volume.
- Eval prompts are hidden from the index via a hash-based filter in tests — agents cannot cheat by indexing the challenge set.
- The task evaluates diagnostic and patching behavior, not training data for model weights.

---

## Reproducibility

### Prerequisites

- Docker and Docker Compose
- Python 3.13+ (for local verification without Docker)

### 1. Clone

```bash
git clone https://github.com/CIPHER-000/rag-incident-investigation.git
cd rag-incident-investigation
```

### 2. Build

```bash
docker compose build
```

The Dockerfile uses `ghcr.io/laude-institute/t-bench/python-3-13` and installs pytest. Application data lives in `environment/app/data/` (extracted from the original bundle archive).

### 3. Run the pipeline (inside container)

```bash
docker compose run --rm app bash -lc "
  python /app/tools/sync_bundle.py &&
  python /app/tools/build_index.py &&
  python /app/tools/run_offline_scoring.py
"
```

Or use the helper script:

```bash
docker compose run --rm app bash /scripts/run_pipeline.sh
```

### 4. Apply the reference solution

```bash
docker compose run --rm app bash /solution/solve.sh
```

This patches `build_index.py` to filter `kind == "document"`, runs the pipeline, and writes `rca.json` + `patch_summary.md`.

### 5. Run tests

```bash
docker compose run --rm \
  -v "$(pwd)/tests:/tests:ro" \
  app bash -lc "pip install pytest==8.4.2 && pytest /tests/test_outputs.py -v -rA"
```

All 20+ behavioral tests should pass after applying the solution.

### 6. Local verification (no Docker)

```bash
pip install -r requirements.txt
python scripts/verify_local.py
```

Expected output:

```json
{
  "fixed_recall@10": 0.5417,
  "baseline_20260505": 0.5417,
  "broken_20260512": 0.8333,
  "indexed_documents": 42,
  "prompts_scored": 24
}
```

### 7. Interpret output

- **`scoring_report.json`** — Post-fix recall should be ~0.54, not ~0.83.
- **`index/index.jsonl`** — One JSON object per line; 42 document entries, zero record-batch IDs.
- **`rca.json`** — Primary cause C4; rejected causes must cite metrics (e.g., recall@10, p95_ms, helpfulness).

---

## Example

### Input: broken indexer behavior

The default `build_index.py` indexes warehouse rollup records:

```python
INDEX_ORIGINS = ["authoring", "warehouse_feed"]
# ...
if family == "rollup":
    entries.append({"content_id": target_id, "kind": "rollup", "body": utterance, ...})
```

A record batch line in `kb_refresh_v2/records/cid_7a9c4e2f.jsonl`:

```json
{"payload": {"canonical_doc_id": "cid_doc_0001", "utterance": "Platform runbook entry 0: describe workflow for team 0 operations."}, "record_id": "rec_0001"}
```

This utterance lexically matches challenge prompt `pr_001`, inflating recall — but in production it surfaces as `"FAQ draft: ... (auto-captured)"` instead of the authored guide.

### Output: fixed scoring report

```json
{
  "challenge_set": "hs_v3",
  "recall@10": 0.5417,
  "prompts_scored": 24
}
```

---

## Engineering decisions

| Decision | Rationale |
|---|---|
| Catalog-driven indexing | Mirrors real CMS/registry patterns; bugs come from metadata misinterpretation |
| Lexical scoring | Deterministic, inspectable, no GPU or model weights required |
| SHA-256 integrity checks | Prevents agents from modifying incident evidence in place |
| Separate staging profiles | `kb_refresh_v2k` tests relocation handling without changing the primary scenario |
| Taxonomy handbook (C1–C6) | Forces structured hypothesis enumeration and rejection |
| Incomplete tooling | The task is to diagnose and patch, not greenfield implement |

---

## What this demonstrates

- **Systems reasoning** across logs, configs, catalogs, and metrics
- **Reliability evaluation** — detecting metric inflation that masks regressions
- **Root cause analysis** with evidence-backed hypothesis rejection
- **Pipeline debugging** in a multi-stage ingest/index/score workflow
- **Production-minded constraints** — determinism, read-only evidence, alternate profile compatibility

---

## Project structure

```
rag-incident-investigation/
├── README.md
├── instruction.md              # Agent task specification
├── task.toml                   # Benchmark metadata (Harbor/t-bench)
├── docker-compose.yml
├── requirements.txt
├── environment/
│   ├── Dockerfile
│   └── app/
│       ├── catalog/            # Content registry
│       ├── config/             # pipeline.toml, retrieval.toml
│       ├── data/               # Staging bundles + challenge sets
│       ├── incident/           # Synthetic incident artifacts
│       ├── tools/              # Pipeline scripts (sync, index, score)
│       └── runbook.md
├── solution/
│   └── solve.sh                # Reference solution
├── scripts/
│   ├── run_pipeline.sh
│   ├── run_tests.sh
│   └── verify_local.py
└── tests/
    ├── test.sh
    └── test_outputs.py         # Behavioral verification (20+ tests)
```

---

## Limitations / future work

- Embedding-based retrieval and hybrid sparse-dense scoring are not implemented (only lexical overlap).
- The production search service itself is not simulated — only offline scoring and exemplar analysis.
- RCA output is schema-validated but not semantically graded beyond taxonomy code and evidence structure.
- No live telemetry ingestion; incident data is static and bundled.

---

## License

MIT
