"""Substack scanner.

Every Substack publication exposes an RSS feed at ``<publication>/feed``.
Users can configure either the full feed URL or the publication root URL; the
scanner automatically appends ``/feed`` if it's missing.
"""

from __future__ import annotations

import logging
from urllib.parse import urlparse, urlunparse

from ._common import (
    clean_summary,
    entry_datetime,
    is_recent,
    normalize_item,
    parse_feed,
)


def _ensure_feed_url(url: str) -> str:
    """Append ``/feed`` to a Substack URL if it isn't already a feed endpoint."""
    if not url:
        return url
    parsed = urlparse(url)
    path = parsed.path or "/"
    lower = path.lower().rstrip("/")
    if lower.endswith("/feed") or lower.endswith("/rss") or lower.endswith(".xml"):
        return url
    new_path = path.rstrip("/") + "/feed"
    return urlunparse(parsed._replace(path=new_path))


def scan(config: dict, logger: logging.Logger) -> list[dict]:
    settings = config.get("settings", {})
    timeout = settings.get("request_timeout", 15)
    user_agent = settings.get("user_agent", "EmergingTechTrendsBot/1.0")
    recency_days = settings.get("recency_days", 7)
    max_items = settings.get("max_items_per_source", 10)

    results: list[dict] = []
    for pub in config.get("substacks", []) or []:
        name = pub.get("name") or pub.get("url") or "Substack"
        url = _ensure_feed_url(pub.get("url", ""))
        if not url:
            logger.warning("Skipping Substack '%s' - missing url", name)
            continue

        logger.info("Fetching Substack feed: %s", name)
        parsed = parse_feed(url, timeout=timeout, user_agent=user_agent)
        if parsed is None or not parsed.entries:
            logger.warning("No entries retrieved from %s", name)
            continue

        count = 0
        for entry in parsed.entries:
            dt = entry_datetime(entry)
            if not is_recent(dt, recency_days):
                continue
            results.append(
                normalize_item(
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    source=name,
                    published=dt,
                    summary=clean_summary(
                        entry.get("summary") or entry.get("description")
                    ),
                    extra={"author": entry.get("author", "")},
                )
            )
            count += 1
            if count >= max_items:
                break
        logger.info("  collected %d post(s) from %s", count, name)
    return results
