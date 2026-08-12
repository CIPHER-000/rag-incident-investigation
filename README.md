# RAG Incident Investigation

A difficult agent-evaluation benchmark built around a realistic RAG production incident. The scenario presents a retrieval pipeline where offline metrics and production quality diverge after a knowledge-base refresh — a failure mode that standard coding and text-generation benchmarks do not capture.

**Author:** Henry Giwa  
**Category:** ML engineering · incident response · retrieval diagnostics  
**Difficulty:** Hard (expert ~90 min · junior ~240 min)

---

## Overview

**RAG Incident Investigation** is a self-contained benchmark environment that places an agent on-call for a fictional documentation search platform, *Meridian Docs Search*. After a scheduled KB refresh, offline retrieval scoring reports improved `recall@10`, while production shadow metrics show declining helpfulness. The agent must investigate bundled incident artifacts, reason over conflicting evidence, patch incomplete pipeline tooling, rebuild the search index, validate the fix, and produce structured deliverables — all within a constrained, read-only evidence layer.

This repository packages the full benchmark: a Dockerized application environment, synthetic incident data, pipeline scripts, behavioral test suite, reference solution (for operators), and task metadata. Agent-facing instructions live in [`instruction.md`](instruction.md); this document is written for human reviewers.

The benchmark was developed as part of benchmark-design work at **Parsewave**, where the objective was to construct difficult, realistic environments for evaluating frontier models on engineering tasks that go beyond isolated code generation.

---

## Why This Benchmark Matters

Frontier LLM evaluation increasingly needs tasks that measure whether a model can **operate as an engineer inside an unfamiliar system** — not merely produce syntactically valid code from a prompt.

Most coding benchmarks ask: *can the model write a function?* This benchmark asks: *can the model investigate an ambiguous production incident, form and reject hypotheses using heterogeneous evidence, modify existing tooling under constraints, and demonstrate that the repair is correct?*

| Gap in traditional benchmarks | What this benchmark exercises |
|---|---|
| Single-file code generation | Multi-stage pipeline debugging (sync → index → score) |
| Explicit problem statements | Inference from incident tickets, logs, and metric snapshots |
| No conflicting signals | Deliberate tension between offline and production metrics |
| Unconstrained edits | Read-only evidence; patches limited to designated tooling |
| Pass/fail on output match | Behavioral verification with integrity checks and determinism |

Production RAG systems are particularly susceptible to failures where **offline retrieval metrics improve while user-facing quality degrades** — for example, when the indexed corpus scope drifts from what the live service should serve. Detecting and repairing that class of failure requires correlating catalog semantics, ingest evidence, scoring reports, and production exemplars. Simple text-generation or algorithmic coding tasks do not test this capability.

This benchmark is designed as an **evaluation environment** for frontier models and autonomous agents. It is not a training dataset and does not, by itself, train or fine-tune any model.

---

## What I Built

The benchmark environment simulates a minimal but realistic ML-ops incident response workflow:

| Component | Description |
|---|---|
| **Synthetic incident package** | Tickets, offline metric snapshots, production shadow data, ingest audit logs, failure exemplars, and a structured cause taxonomy |
| **Content registry & staging bundles** | Catalog metadata and versioned KB refresh profiles (`kb_refresh_v1`, `v2`, `v2k`) with docs and record batches |
| **RAG refresh pipeline** | Three Python tools — bundle sync, index construction, offline scoring — with deliberately incomplete indexing logic |
| **Reference challenge set** | Held-out prompts and relevance labels (`hs_v3`) for deterministic offline evaluation |
| **Behavioral verifier** | Pytest suite with SHA-256 integrity guards on read-only artifacts |
| **Docker environment** | Reproducible container based on Python 3.13 with bundled data and mounted test/solution volumes |
| **Task specification** | [`instruction.md`](instruction.md) defines agent deliverables; [`task.toml`](task.toml) carries benchmark metadata |

The environment is intentionally **under-specified at the code level**: the agent must discover what is wrong by reading evidence, not by following a README.

---

## Benchmark Design

The task requires an agent to demonstrate several engineering capabilities at a high level:

1. **Multi-artifact reasoning** — Correlate incident tickets, metric JSON, ingest logs, catalog entries, and production exemplars into a coherent picture.
2. **Hypothesis formation and rejection** — The incident narrative suggests plausible but incorrect explanations (e.g., model/encoder changes, latency regression). The agent must reject these using metric evidence and identify the actual failure mode.
3. **Pipeline comprehension** — Trace data flow through bundle synchronization, index construction, and offline scoring without rewriting the platform.
4. **Constraint adherence** — Do not modify read-only incident artifacts, reference data, catalog files, staging bundles, or the runbook.
5. **Correct repair validation** — Rebuild the index, rerun scoring, and show that post-fix metrics align with pre-incident baselines rather than the inflated post-refresh snapshot.
6. **Structured reporting** — Produce an RCA (`rca.json`) with taxonomy-coded cause, evidence paths, rejected alternatives, and a patch summary.
7. **Robustness** — The repair must generalize to alternate staging profiles bundled in the environment.

Deliverables expected from a successful run:

| Output | Purpose |
|---|---|
| `rca.json` | Structured root-cause analysis referencing the incident taxonomy |
| `scoring_report.json` | Post-repair offline retrieval metrics |
| `index/index.jsonl` | Rebuilt search index |
| `patch_summary.md` | Brief summary for the on-call team |

---

## System Architecture

```mermaid
flowchart TB
    classDef evidence fill:#fef3c7,stroke:#d97706,color:#1c1917
    classDef config fill:#dbeafe,stroke:#2563eb,color:#1c1917
    classDef agent fill:#ede9fe,stroke:#7c3aed,color:#1c1917
    classDef pipeline fill:#d1fae5,stroke:#059669,color:#1c1917
    classDef eval fill:#fee2e2,stroke:#dc2626,color:#1c1917
    classDef output fill:#f3f4f6,stroke:#6b7280,color:#1c1917

    subgraph IE["Incident Evidence"]
        direction TB
        IE1["Incident ticket & deploy notes"]
        IE2["Offline metric snapshots"]
        IE3["Production shadow metrics"]
        IE4["Ingest audit log"]
        IE5["Failure exemplars"]
        IE6["Cause taxonomy handbook"]
    end

    subgraph CC["Content & Configuration"]
        direction TB
        CC1["Content registry<br/><code>catalog/content_registry.json</code>"]
        CC2["Pipeline config<br/><code>config/pipeline.toml</code>"]
        CC3["Staging bundles<br/><code>data/staging/bundles/*</code>"]
        CC4["Reference challenge set<br/><code>data/reference/challenge_sets/hs_v3/</code>"]
    end

    subgraph AW["Agent Workspace"]
        direction TB
        AW1["Task specification<br/><code>instruction.md</code>"]
        AW2["Investigation &<br/>hypothesis testing"]
        AW3["Tool patches<br/><code>tools/*.py</code>"]
        AW4["Generated artifacts<br/><code>output/</code>"]
    end

    subgraph RP["RAG Pipeline"]
        direction LR
        RP1["sync_bundle.py<br/>Stage profile → workspace"]
        RP2["build_index.py<br/>Workspace + catalog → index"]
        RP3["index.jsonl<br/>Search corpus"]
        RP4["run_offline_scoring.py<br/>Recall@10 vs challenge set"]
    end

    subgraph BE["Behavioral Evaluation"]
        direction TB
        BE1["Environment integrity<br/>SHA-256 guards"]
        BE2["Deliverable schema checks"]
        BE3["Retrieval metric bands"]
        BE4["Index corpus alignment"]
        BE5["Determinism & profile variants"]
    end

    subgraph OUT["Outputs & Verdict"]
        direction TB
        OUT1["rca.json"]
        OUT2["scoring_report.json"]
        OUT3["index/index.jsonl"]
        OUT4["patch_summary.md"]
        OUT5["Pass / fail verdict"]
    end

    IE --> AW2
    CC --> AW2
    CC3 --> RP1
    CC1 --> RP2
    CC2 --> RP1 & RP2 & RP4
    CC4 --> RP4

    AW1 --> AW2
    AW2 --> AW3
    AW3 --> RP1

    RP1 --> RP2 --> RP3 --> RP4
    RP4 --> AW4
    AW2 --> AW4

    AW4 --> BE
    RP3 --> BE
    CC4 --> BE

    BE --> OUT
    AW4 --> OUT1 & OUT2 & OUT3 & OUT4
    BE --> OUT5

    class IE1,IE2,IE3,IE4,IE5,IE6 evidence
    class CC1,CC2,CC3,CC4 config
    class AW1,AW2,AW3,AW4 agent
    class RP1,RP2,RP3,RP4 pipeline
    class BE1,BE2,BE3,BE4,BE5 eval
    class OUT1,OUT2,OUT3,OUT4,OUT5 output
```

### Component summary

**Incident Evidence** — Static, read-only artifacts describing the production incident: what changed during the KB refresh, how offline and shadow metrics diverged, and exemplars of user-facing retrieval failures. Agents use these to form and test hypotheses.

**Content & Configuration** — The content registry defines typed entries (documents, record batches) with metadata. Staging bundles represent versioned KB refresh profiles. Pipeline configuration wires paths for sync, indexing, and scoring. The reference challenge set provides held-out evaluation prompts.

**Agent Workspace** — The agent reads [`instruction.md`](instruction.md), investigates evidence, patches pipeline tooling, and writes deliverables to `output/`. The workspace directory (`workspace/current/`) is populated at runtime by the sync step.

**RAG Pipeline** — A three-stage refresh workflow: copy a staging profile into the workspace, build a search index from workspace files and catalog metadata, then score retrieval quality offline using lexical token overlap against the challenge set.

**Behavioral Evaluation** — The pytest verifier ([`tests/test_outputs.py`](tests/test_outputs.py)) checks deliverable presence and schema, environment integrity, retrieval metric bands, index corpus alignment, determinism across rebuilds, and compatibility with alternate staging profiles — without relying on static string matching of agent prose.

**Outputs & Verdict** — Successful runs produce structured RCA and scoring artifacts. The verifier emits a binary pass/fail based on behavioral criteria.

---

## Evaluation Methodology

Evaluation is **behavioral**, not answer-key based. The verifier inspects what the agent produced and how the repaired pipeline behaves, rather than grading free-text explanations for semantic similarity.

| Evaluation dimension | Mechanism |
|---|---|
| **Evidence integrity** | SHA-256 hashes ensure incident, config, catalog, and reference files are unmodified |
| **Deliverable completeness** | Required output files exist with valid JSON/Markdown structure |
| **RCA structure** | Taxonomy-coded cause, evidence artifact paths spanning multiple source types, rejected alternatives with metric citations |
| **Retrieval correctness** | Post-repair `recall@10` must fall within a defined band of the pre-refresh baseline and materially below the post-refresh snapshot |
| **Index alignment** | Indexed content IDs must match the document corpus implied by workspace files and catalog metadata |
| **Production plausibility** | Top retrieval hits for bundled failure exemplars must reference appropriate catalog content types |
| **Determinism** | Repeated sync-and-build cycles produce identical index output |
| **Profile generalization** | Repair works when syncing an alternate staging profile where content layout differs |

### Scoring function

Offline retrieval scoring uses deterministic **lexical token overlap**:

```python
score(query, doc) = |tokens(query) ∩ tokens(doc)| / |tokens(query)|
```

`recall@10` is the fraction of labeled prompts where at least one relevant document ID appears in the top 10 ranked index entries. This keeps evaluation inspectable and reproducible without requiring model weights or GPU infrastructure.

### Incident metrics (bundled snapshots)

The environment ships metric snapshots that define the incident timeline. These are part of the evidence layer, not answers to memorize:

| Snapshot | recall@10 | Context |
|---|---|---|
| Pre-refresh (2026-05-05) | 0.5417 | Baseline offline evaluation |
| Post-refresh (2026-05-12) | 0.8333 | Offline evaluation after KB refresh |
| Production helpfulness | 4.2 → 3.1 | Shadow metric, weeks 2026-W18 → W19 |

A successful repair should restore offline metrics to the pre-refresh band while explaining why the post-refresh snapshot was misleading.

---

## Reproducibility

### Prerequisites

- Docker and Docker Compose
- Python 3.13+ (optional, for local scripts)

### Clone and build

```bash
git clone https://github.com/CIPHER-000/rag-incident-investigation.git
cd rag-incident-investigation
docker compose build
```

The Docker image uses `ghcr.io/laude-institute/t-bench/python-3-13`, installs pytest, and bundles application data under `environment/app/data/`.

### Run the default pipeline

```bash
docker compose run --rm app bash -lc "
  python /app/tools/sync_bundle.py &&
  python /app/tools/build_index.py &&
  python /app/tools/run_offline_scoring.py
"
```

Or via the helper script:

```bash
docker compose run --rm app bash /scripts/run_pipeline.sh
```

This executes the bundled (pre-repair) tooling and writes outputs under `/app/output/`.

### Run the behavioral verifier

Mount the test suite and execute pytest inside the container:

```bash
docker compose run --rm app bash -lc "pytest /tests/test_outputs.py -v -rA"
```

The verifier expects agent deliverables to already exist in `/app/output/`. For benchmark operator validation, a reference implementation is provided at [`solution/solve.sh`](solution/solve.sh).

### Local verification (no Docker)

```bash
pip install -r requirements.txt
python scripts/verify_local.py
```

This script exercises the pipeline logic against bundled data using host paths. It is intended for environment smoke-testing, not for agent evaluation.

---

## Example

### The incident signal

The bundled incident ticket (`environment/app/incident/ticket.md`) describes the core tension:

> Encoder package e5-small-v2.1 shipped with the 2026-05-12 refresh. Offline scoring reports recall@10 rising from 0.54 to 0.83 while shadow helpfulness fell from 4.2 to 3.1. Initial triage suspects embedding drift; confirm against catalog and ingest evidence before changing models.

An agent must treat this as a **starting hypothesis**, not a conclusion. The environment contains additional evidence — ingest logs, encoder shift reports, service timing data, catalog metadata, and production failure exemplars — that may support or refute the initial narrative.

### Pipeline invocation

```bash
python /app/tools/sync_bundle.py
python /app/tools/build_index.py
python /app/tools/run_offline_scoring.py
```

### Expected deliverable shape (rca.json)

```json
{
  "primary_cause_code": "C?",
  "summary": "...",
  "evidence_artifacts": ["incident/...", "catalog/...", "..."],
  "rejected_causes": [
    {"code": "C?", "reason": "... recall@10 ..."}
  ],
  "fix_summary": "...",
  "confidence": "high"
}
```

Cause codes C1–C6 are defined in the bundled taxonomy handbook. The verifier checks structural validity and behavioral consequences of the repair, not the prose quality of the summary.

---

## Engineering Decisions

| Decision | Rationale |
|---|---|
| **Catalog-driven indexing** | Mirrors real CMS/registry patterns where metadata governs ingest scope |
| **Lexical scoring** | Deterministic, inspectable, no GPU or embedding model required |
| **SHA-256 integrity checks** | Prevents tampering with read-only evidence artifacts |
| **Multiple staging profiles** | Tests whether repairs generalize beyond the default sync profile |
| **Structured cause taxonomy** | Forces explicit hypothesis enumeration and rejection |
| **Incomplete tooling** | The task is diagnostic repair, not greenfield implementation |
| **Separate agent instructions** | [`instruction.md`](instruction.md) serves the agent; README serves human reviewers |

---

## What This Demonstrates

This project reflects benchmark-development work focused on **frontier model evaluation for realistic engineering scenarios**:

- Investigating ambiguous failures from heterogeneous evidence
- Reasoning about ML pipeline behavior where metrics can mislead
- Modifying existing code under explicit constraints
- Validating repairs through behavioral tests, not just unit assertions
- Producing auditable artifacts (RCA, scoring reports) suitable for operational review

It is representative of the broader Parsewave objective: build environments where success requires sustained, context-aware engineering — the kind of capability that matters when deploying autonomous agents against production systems, and the kind that conventional coding benchmarks systematically under-measure.

---

## Repository Structure

```
rag-incident-investigation/
├── README.md                   # Human-facing documentation (this file)
├── instruction.md              # Agent task specification
├── task.toml                   # Benchmark metadata
├── docker-compose.yml          # Container orchestration
├── requirements.txt            # Python dependencies for local scripts
├── LICENSE
├── environment/
│   ├── Dockerfile
│   └── app/
│       ├── catalog/            # Content registry
│       ├── config/             # Pipeline and retrieval configuration
│       ├── data/               # Staging bundles and reference challenge sets
│       ├── incident/           # Synthetic incident evidence (read-only)
│       ├── tools/              # Pipeline scripts (agent-modifiable)
│       └── runbook.md          # Operational runbook (read-only)
├── solution/
│   └── solve.sh                # Reference implementation (benchmark operators)
├── scripts/
│   ├── run_pipeline.sh         # Pipeline runner
│   ├── run_tests.sh            # Test runner
│   └── verify_local.py         # Host-side smoke test
└── tests/
    ├── test.sh                 # Verifier entrypoint
    └── test_outputs.py         # Behavioral test suite
```

---

## Limitations / Future Work

- Offline scoring uses lexical overlap only; embedding-based or hybrid retrieval is not implemented.
- The production search service is not simulated — evaluation covers offline scoring and exemplar analysis.
- RCA output is schema- and behavior-validated; free-text summaries are not semantically graded.
- Incident data is static and synthetic, designed for diagnostic reasoning rather than telemetry volume.
- The benchmark evaluates agent capability; it is not, by itself, a model training pipeline.

---

## License

MIT — see [LICENSE](LICENSE).
