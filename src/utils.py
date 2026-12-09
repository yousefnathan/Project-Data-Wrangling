"""Shared utilities: config loading, UTC logging, SHA-256 hashing, and manifest verification."""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml


def get_project_root() -> Path:
    """Return the root directory of the project (parent of src/)."""
    return Path(__file__).resolve().parent.parent


def load_config(config_path: Path | None = None) -> dict[str, Any]:
    """Load config.yaml relative to project root."""
    root = get_project_root()
    path = config_path or (root / "config.yaml")
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def ensure_directories(cfg: dict[str, Any]) -> None:
    """Create all mandatory project directories if they do not exist."""
    root = get_project_root()
    dirs = [
        cfg["paths"]["raw_dir"],
        cfg["sources"]["aladhan"]["cache_dir"],
        cfg["paths"]["interim_dir"],
        cfg["paths"]["rejected_dir"],
        cfg["paths"]["final_dir"],
        cfg["paths"]["reports_dir"],
        cfg["paths"]["figures_dir"],
        "notebooks",
        Path(cfg["paths"]["log_file"]).parent.as_posix(),
    ]
    for d in dirs:
        (root / d).mkdir(parents=True, exist_ok=True)


def setup_logger(cfg: dict[str, Any], name: str = "pipeline") -> logging.Logger:
    """Configure a logger that writes UTC timestamps to logs/pipeline.log and stdout."""
    root = get_project_root()
    log_path = root / cfg["paths"]["log_file"]
    log_path.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)sZ | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )
    formatter.converter = time.gmtime  # Force UTC timestamps

    file_handler = logging.FileHandler(log_path, encoding="utf-8")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file in chunks."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_manifest(cfg: dict[str, Any], logger: logging.Logger) -> bool:
    """Verify every file listed in data/raw/MANIFEST.csv matches its recorded SHA-256 hash."""
    root = get_project_root()
    manifest_path = root / cfg["paths"]["manifest_path"]
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found at {manifest_path}. Run ingestion first.")

    df = pd.read_csv(manifest_path)
    all_ok = True
    for _, row in df.iterrows():
        target = root / str(row["file"])
        if not target.exists():
            logger.error("Manifest file missing: %s", target)
            all_ok = False
            continue
        actual_hash = compute_sha256(target)
        if actual_hash != str(row["sha256"]):
            logger.error(
                "Hash mismatch for %s! Expected %s, got %s",
                row["file"],
                row["sha256"],
                actual_hash,
            )
            all_ok = False
        else:
            logger.info("Hash verified OK: %s (%s...)", row["file"], actual_hash[:12])

    if not all_ok:
        raise ValueError("Raw manifest SHA-256 verification failed.")
    return True
