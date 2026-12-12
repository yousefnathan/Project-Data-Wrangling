"""Stage 8: Single-Command Orchestrator for Project 25 Pipeline."""

from __future__ import annotations

import argparse
from typing import Callable

from src.cleaning import run_cleaning
from src.ingestion import run_ingestion
from src.integration import run_integration
from src.profiling import run_profiling
from src.transformation import run_transformation
from src.utils import ensure_directories, load_config, setup_logger, verify_manifest
from src.validation import run_validation
from src.visualization import run_visualization

STAGES: dict[str, Callable[[], None]] = {
    "profiling": run_profiling,
    "cleaning": run_cleaning,
    "transformation": run_transformation,
    "integration": run_integration,
    "validation": run_validation,
    "visualization": run_visualization,
}

STAGE_ORDER = [
    "profiling",
    "cleaning",
    "transformation",
    "integration",
    "validation",
    "visualization",
]


def main() -> None:
    """Parse CLI flags and execute the full offline/online pipeline or a single stage."""
    parser = argparse.ArgumentParser(description="Project 25 — Egypt Calendar, Holidays & Prayer Times Pipeline")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--offline",
        action="store_true",
        help="Verify MANIFEST.csv SHA-256 hashes and run Stages 2-7 offline (default).",
    )
    mode_group.add_argument(
        "--fetch",
        action="store_true",
        help="Run Stage 1 ingestion reusing existing local caches and fetching only missing files before Stages 2-7.",
    )
    mode_group.add_argument(
        "--refresh",
        action="store_true",
        help="Force Stage 1 re-download of raw sources and update manifest timestamps before Stages 2-7.",
    )
    parser.add_argument(
        "--stage",
        choices=STAGE_ORDER,
        default=None,
        help="Re-run only a single stage from saved data.",
    )
    args = parser.parse_args()

    cfg = load_config()
    ensure_directories(cfg)
    logger = setup_logger(cfg, "pipeline")

    if args.stage:
        logger.info("Running single stage: %s", args.stage)
        STAGES[args.stage]()
        logger.info("Single stage '%s' completed successfully.", args.stage)
        return

    if args.refresh:
        logger.info("Running Stage 1 (forced refresh with --refresh)...")
        run_ingestion(sample_only=False, refresh=True)
    elif args.fetch:
        logger.info("Running Stage 1 (fetch missing / reuse cache with --fetch)...")
        run_ingestion(sample_only=False, refresh=False)
    else:
        logger.info("Running in --offline mode: verifying MANIFEST.csv SHA-256 hashes...")
        verify_manifest(cfg, logger)

    for stage_name in STAGE_ORDER:
        logger.info("=== Starting stage: %s ===", stage_name)
        STAGES[stage_name]()

    logger.info("Full pipeline completed successfully.")


if __name__ == "__main__":
    main()
