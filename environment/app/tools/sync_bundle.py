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
