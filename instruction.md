You are on-call for Meridian Docs Search. After the 2026-05-12 KB refresh, offline scoring improved while production shadow quality fell. Incident artifacts are in `/app/incident/`; refresh tooling in `/app/tools/` is incomplete.

Investigate, patch tooling, rebuild the index, rerun offline scoring, and document findings. Do not replace the platform.

Run:

```text
python /app/tools/sync_bundle.py
python /app/tools/build_index.py
python /app/tools/run_offline_scoring.py
```

Config: `/app/config/pipeline.toml`. Registry: `/app/catalog/content_registry.json`. Reference prompts: `/app/data/reference/challenge_sets/hs_v3/`.

Write under `/app/output/`:

- `rca.json` — taxonomy at `/app/incident/taxonomy_handbook.md`
- `scoring_report.json` — post-fix offline scores
- `index/index.jsonl` — rebuilt index
- `patch_summary.md` — brief team summary

`rca.json` fields: `primary_cause_code` (C1–C6), `summary`, `evidence_artifacts`, `rejected_causes` [{code, reason}], `fix_summary`, `confidence`. Each `evidence_artifacts` entry must be a bare path to an existing file under `/app` (no inline notes or metric text). List at least three paths spanning incident, catalog/registry, config, and data bundles. Rejections must cite incident JSON metrics (e.g. recall@10, p95_ms, helpfulness) in `reason`, not in paths.

Acceptance:

- Cause matches evidence; at least two rejected causes with metric reasons, including C1 unless primary.
- Rebuilt index must match the corpus the live service indexes; justify scope from incident, catalog, and ingest evidence.
- Post-fix recall@10 falls materially below `/app/incident/offline_metrics_20260512.json` and near `/app/incident/offline_metrics_20260505.json`.
- Rebuilds are deterministic. Patch works for alternate sync profiles in bundled staging data.

Tools exit 0 on success. Do not modify read-only incident, reference, config, catalog, staging bundle data under `/app/data/staging/bundles/`, or `/app/runbook.md`.
