# Meridian refresh runbook

1. Run `python /app/tools/sync_bundle.py`
2. Run `python /app/tools/build_index.py`
3. Run `python /app/tools/run_offline_scoring.py`

Compare offline metrics to the latest incident snapshots before closing the refresh ticket.
