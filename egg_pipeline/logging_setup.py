"""Timestamped per-run logging.

Every pipeline run writes a log file to ``output/logs/run_<timestamp>.log`` capturing
which images were processed, the parameters used, egg counts, and warnings. The
timestamp is taken once at run start and passed in (keeps things reproducible/testable).
"""
from __future__ import annotations

import logging
from pathlib import Path


def make_logger(output_dir: Path, run_id: str, name: str = "egg_pipeline") -> logging.Logger:
    """Create a logger that writes to both stdout and a timestamped file."""
    log_dir = Path(output_dir) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"run_{run_id}.log"

    logger = logging.getLogger(f"{name}.{run_id}")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.propagate = False

    fmt = logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s",
                            datefmt="%Y-%m-%d %H:%M:%S")

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)

    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    logger.info("log file: %s", log_path)
    return logger
