#!/usr/bin/env python3
"""
backup.py

JSON-driven file backup utility.

Usage:
    python3 backup.py [--config CONFIG] [--dest-root DEST] [--log LOG] [--dry-run] [--archive] [--recursive]

Behavior:
- Reads a JSON config providing `files_to_backup` (array) and `backup_directory_name` (string).
- Creates a timestamped directory under <dest-root>/<backup_directory_name>/backup_<timestamp>.
- Expands ~ and environment variables, preserves absolute-path structure in destination.
- Copies files with shutil.copy2 (metadata preserved).
- Optional: recursive directory copy and .tar.gz archive creation.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable, Tuple

LOG_FORMAT = "%(asctime)s %(levelname)s %(message)s"
DEFAULT_CONFIG_FILE = Path("config.json")
DEFAULT_LOG_FILE = Path("backup_log.txt")
DEFAULT_DEST_ROOT = Path.cwd()
TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S"


def configure_logging(log_path: Path, level: int = logging.INFO) -> None:
    """Configure logging to stderr and to a file (append)."""
    logging.basicConfig(level=level, format=LOG_FORMAT, handlers=[logging.StreamHandler(sys.stderr)])
    fh = logging.FileHandler(log_path, mode="a", encoding="utf-8")
    fh.setFormatter(logging.Formatter(LOG_FORMAT))
    logging.getLogger().addHandler(fh)


def load_config(path: Path) -> dict:
    """Load JSON config; raise FileNotFoundError or JSONDecodeError on error."""
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_backup_name(name: str) -> str:
    """Ensure backup_directory_name is a single safe path component (no slashes)."""
    if not name or any(sep in name for sep in (os.path.sep, os.path.altsep or "")):
        raise ValueError("backup_directory_name must be a single folder name (no slashes).")
    return name.strip()


def make_timestamped_dest(base: Path, backup_name: str, ts: str | None = None) -> Path:
    """Create and return destination: base / backup_name / backup_<ts>."""
    ts = ts or datetime.now().strftime(TIMESTAMP_FORMAT)
    parent = base / backup_name
    parent.mkdir(parents=True, exist_ok=True)
    dest = parent / f"backup_{ts}"
    dest.mkdir(exist_ok=False)
    return dest


def expand_source(path_str: str) -> Path:
    """Expand ~ and env vars and return a Path (do not resolve symlinks)."""
    expanded = os.path.expanduser(os.path.expandvars(path_str))
    return Path(expanded)


def relative_destination_for(src: Path) -> Path:
    """Map a source path to a relative destination path (preserve structure)."""
    if src.is_absolute():
        return Path(str(src).lstrip(os.path.sep))
    return Path(src)


def copy_one(src: Path, dst: Path) -> None:
    """Copy a single file, preserving metadata; raise on failure."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def run_backup(
    sources: Iterable[str],
    dest_root: Path,
    dry_run: bool = False,
    recursive: bool = False,
) -> Tuple[int, int, int]:
    """
    Execute backup run. Returns (copied_count, missing_count, failed_count).
    - Skips directories unless recursive=True.
    - Missing files counted and reported.
    """
    copied = 0
    missing = 0
    failed = 0

    for raw in sources:
        if not isinstance(raw, str) or not raw:
            logging.warning("Skipping invalid config entry: %r", raw)
            continue

        src = expand_source(raw)
        if not src.exists():
            logging.warning("Missing: %s -> %s", raw, src)
            missing += 1
            continue

        if src.is_dir():
            if recursive:
                for root, _, files in os.walk(src):
                    root_path = Path(root)
                    for fname in files:
                        src_file = root_path / fname
                        rel = relative_destination_for(src_file)
                        dst = dest_root / rel
                        if dry_run:
                            logging.info("DRY RUN: would copy %s -> %s", src_file, dst)
                            copied += 1
                        else:
                            try:
                                copy_one(src_file, dst)
                                logging.info("Copied: %s -> %s", src_file, dst)
                                copied += 1
                            except Exception as exc:
                                logging.error("Failed copying %s -> %s: %s", src_file, dst, exc)
                                failed += 1
            else:
                logging.info("Skipping directory (not recursive): %s", src)
            continue

        rel = relative_destination_for(src)
        dst = dest_root / rel
        if dry_run:
            logging.info("DRY RUN: would copy %s -> %s", src, dst)
            copied += 1
            continue

        try:
            copy_one(src, dst)
            logging.info("Copied: %s -> %s", src, dst)
            copied += 1
        except Exception as exc:
            logging.error("Failed copying %s -> %s: %s", src, dst, exc)
            failed += 1

    return copied, missing, failed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(prog="backup.py", description="JSON-driven file backup utility")
    p.add_argument("--config", "-c", type=Path, default=DEFAULT_CONFIG_FILE, help="Path to JSON config")
    p.add_argument("--dest-root", "-d", type=Path, default=DEFAULT_DEST_ROOT, help="Base directory for backups")
    p.add_argument("--log", "-l", type=Path, default=DEFAULT_LOG_FILE, help="Log file path")
    p.add_argument("--dry-run", action="store_true", help="Show actions without copying")
    p.add_argument("--archive", action="store_true", help="Create a .tar.gz archive of the backup")
    p.add_argument("--recursive", action="store_true", help="Copy directories recursively")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entry point; returns a shell-friendly exit code."""
    args = parse_args(argv)
    configure_logging(args.log)

    logging.info("Starting backup run")
    try:
        cfg = load_config(args.config)
    except FileNotFoundError:
        logging.error("Config file not found: %s", args.config)
        return 2
    except json.JSONDecodeError as exc:
        logging.error("Invalid JSON in config: %s (%s)", args.config, exc)
        return 2

    backup_name = cfg.get("backup_directory_name")
    try:
        backup_name = validate_backup_name(backup_name or "")
    except Exception as exc:
        logging.error("Invalid backup_directory_name: %s", exc)
        return 2

    try:
        dest = make_timestamped_dest(Path(args.dest_root), backup_name)
    except Exception as exc:
        logging.error("Failed to create destination directory: %s", exc)
        return 2

    sources = cfg.get("files_to_backup", [])
    if not isinstance(sources, list):
        logging.error("files_to_backup must be a JSON array")
        return 2

    copied, missing, failed = run_backup(sources, dest, dry_run=args.dry_run, recursive=args.recursive)

    logging.info("Run summary: copied=%d missing=%d failed=%d dest=%s", copied, missing, failed, dest)

    if args.archive and not args.dry_run:
        try:
            shutil.make_archive(str(dest), "gztar", root_dir=dest.parent, base_dir=dest.name)
            logging.info("Created archive: %s", dest.with_suffix(".tar.gz"))
        except Exception as exc:
            logging.error("Failed to create archive: %s", exc)
            failed += 1

    if failed > 0:
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())