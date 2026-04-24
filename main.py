#!/usr/bin/env python3
"""Emerging Tech Trends - daily briefing generator.

Usage:
    python main.py                       # use ./config.yaml, write report to ./reports/
    python main.py --config other.yaml   # use an alternate config file
    python main.py --output-dir out/     # override output directory
    python main.py --dry-run             # print the report to stdout instead of saving
    python main.py --verbose             # enable DEBUG logging

Exit codes:
    0   success
    1   configuration error (missing / malformed config)
    2   unexpected error during scanning or report generation
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scanners import (
    hackernews_scanner,
    linkedin_scanner,
    rss_scanner,
    substack_scanner,
    youtube_scanner,
)
from report_generator import build_report, write_report


LOG_FMT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"


def _setup_logging(verbose: bool) -> logging.Logger:
    level = logging.DEBUG if verbose else logging.INFO
    # Log to both stderr and a rotating file under ./logs/.
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)
    log_file = logs_dir / f"{datetime.now(tz=timezone.utc).strftime('%Y-%m-%d')}.log"

    handlers: list[logging.Handler] = [
        logging.StreamHandler(sys.stderr),
        logging.FileHandler(log_file, encoding="utf-8"),
    ]
    for h in handlers:
        h.setFormatter(logging.Formatter(LOG_FMT))

    root = logging.getLogger()
    root.setLevel(level)
    # Remove any existing handlers (useful when running repeatedly in tests).
    for existing in list(root.handlers):
        root.removeHandler(existing)
    for h in handlers:
        root.addHandler(h)

    return logging.getLogger("emerging-tech-trends")


def _load_config(path: Path) -> dict[str, Any]:
    """Load a YAML or JSON config file."""
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        try:
            import yaml  # type: ignore
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError(
                "PyYAML is required to read YAML config files. "
                "Install it with: pip install pyyaml"
            ) from exc
        data = yaml.safe_load(text)
    elif suffix == ".json":
        data = json.loads(text)
    else:
        raise ValueError(
            f"Unsupported config extension '{suffix}'. Use .yaml, .yml, or .json."
        )

    if not isinstance(data, dict):
        raise ValueError("Config file must contain a top-level mapping/object.")
    return data


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="emerging-tech-trends",
        description="Scan public tech sources and generate a daily briefing.",
    )
    p.add_argument(
        "-c", "--config", default="config.yaml",
        help="Path to config file (YAML or JSON). Default: config.yaml",
    )
    p.add_argument(
        "-o", "--output-dir", default=None,
        help="Directory where reports will be written (overrides config).",
    )
    p.add_argument(
        "--dry-run", action="store_true",
        help="Print the report to stdout without writing to disk.",
    )
    p.add_argument(
        "-v", "--verbose", action="store_true",
        help="Enable DEBUG-level logging.",
    )
    return p.parse_args(argv)


def run(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logger = _setup_logging(args.verbose)

    config_path = Path(args.config).expanduser().resolve()
    try:
        config = _load_config(config_path)
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        logger.error("Failed to load config: %s", exc)
        return 1

    logger.info("Loaded config from %s", config_path)
    settings = config.setdefault("settings", {})
    output_dir = Path(args.output_dir or settings.get("output_dir", "reports"))

    # Run every scanner, catching per-scanner errors so one bad source doesn't
    # take down the whole report.
    buckets: dict[str, list[dict]] = {
        "news": [],
        "hackernews": [],
        "youtube": [],
        "substack": [],
        "linkedin": [],
        "custom": [],
    }

    scanner_map = [
        ("news", "Tech news RSS", lambda: rss_scanner.scan_news(config, logger)),
        ("hackernews", "Hacker News", lambda: hackernews_scanner.scan(config, logger)),
        ("youtube", "YouTube channels", lambda: youtube_scanner.scan(config, logger)),
        ("substack", "Substack", lambda: substack_scanner.scan(config, logger)),
        ("linkedin", "LinkedIn", lambda: linkedin_scanner.scan(config, logger)),
        ("custom", "Custom feeds", lambda: rss_scanner.scan_custom(config, logger)),
    ]

    for key, label, runner in scanner_map:
        logger.info("=== Scanning: %s ===", label)
        try:
            buckets[key] = runner() or []
        except Exception as exc:  # noqa: BLE001 - we want to keep going
            logger.exception("Scanner '%s' failed: %s", label, exc)
            buckets[key] = []

    generated_at = datetime.now(tz=timezone.utc)
    report = build_report(buckets=buckets, config=config, generated_at=generated_at)

    if args.dry_run:
        sys.stdout.write(report)
        return 0

    path = write_report(report, output_dir=output_dir, generated_at=generated_at)
    logger.info("Report written: %s", path)
    print(str(path))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(run())
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001
        logging.exception("Unhandled error: %s", exc)
        sys.exit(2)
