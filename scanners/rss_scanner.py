"""Generic RSS/Atom scanner used for tech news outlets and custom feeds."""

from __future__ import annotations

import logging
from typing import Iterable

from ._common import (
    clean_summary,
    entry_datetime,
    is_recent,
    normalize_item,
    parse_feed,
)


def _scan_feed_list(
    feeds: Iterable[dict],
    *,
    timeout: int,
    user_agent: str,
    recency_days: int,
    max_items_per_source: int,
    logger: logging.Logger,
) -> list[dict]:
    results: list[dict] = []
    for feed in feeds or []:
        name = feed.get("name") or feed.get("url") or "Unknown feed"
        url = feed.get("url")
        if not url:
            logger.warning("Skipping feed '%s' - missing url", name)
            continue

        logger.info("Fetching RSS feed: %s (%s)", name, url)
        parsed = parse_feed(url, timeout=timeout, user_agent=user_agent)
        if parsed is None or not parsed.entries:
            logger.warning("No entries retrieved from %s", name)
            continue

        count = 0
        for entry in parsed.entries:
            dt = entry_datetime(entry)
            if not is_recent(dt, recency_days):
                continue
            item = normalize_item(
                title=entry.get("title", ""),
                url=entry.get("link", ""),
                source=name,
                published=dt,
                summary=clean_summary(
                    entry.get("summary") or entry.get("description")
                ),
                extra={"author": entry.get("author", "")},
            )
            results.append(item)
            count += 1
            if count >= max_items_per_source:
                break
        logger.info("  collected %d item(s) from %s", count, name)
    return results


def scan_news(config: dict, logger: logging.Logger) -> list[dict]:
    """Scan the ``tech_news_rss`` section of the config."""
    settings = config.get("settings", {})
    return _scan_feed_list(
        config.get("tech_news_rss", []),
        timeout=settings.get("request_timeout", 15),
        user_agent=settings.get("user_agent", "EmergingTechTrendsBot/1.0"),
        recency_days=settings.get("recency_days", 7),
        max_items_per_source=settings.get("max_items_per_source", 10),
        logger=logger,
    )


def scan_custom(config: dict, logger: logging.Logger) -> list[dict]:
    """Scan the ``custom_feeds`` catch-all section."""
    settings = config.get("settings", {})
    return _scan_feed_list(
        config.get("custom_feeds", []),
        timeout=settings.get("request_timeout", 15),
        user_agent=settings.get("user_agent", "EmergingTechTrendsBot/1.0"),
        recency_days=settings.get("recency_days", 7),
        max_items_per_source=settings.get("max_items_per_source", 10),
        logger=logger,
    )
