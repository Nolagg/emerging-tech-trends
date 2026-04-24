"""Scanner for Hacker News top/best/new stories using the official Firebase API.

Docs: https://github.com/HackerNews/API
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from ._common import http_get, normalize_item

_API_BASE = "https://hacker-news.firebaseio.com/v0"


def scan(config: dict, logger: logging.Logger) -> list[dict]:
    hn_cfg = config.get("hacker_news", {}) or {}
    if not hn_cfg.get("enabled", True):
        logger.info("Hacker News scanner disabled via config")
        return []

    settings = config.get("settings", {})
    timeout = settings.get("request_timeout", 15)
    user_agent = settings.get("user_agent", "EmergingTechTrendsBot/1.0")

    story_type = hn_cfg.get("story_type", "top")
    if story_type not in {"top", "best", "new"}:
        logger.warning("Unknown HN story_type '%s', defaulting to 'top'", story_type)
        story_type = "top"
    max_stories = int(hn_cfg.get("max_stories", 15))

    index_url = f"{_API_BASE}/{story_type}stories.json"
    logger.info("Fetching Hacker News %s stories", story_type)
    resp = http_get(index_url, timeout=timeout, user_agent=user_agent)
    if resp is None:
        logger.warning("Failed to fetch HN story index")
        return []

    try:
        ids = resp.json()[:max_stories]
    except ValueError:
        logger.warning("Invalid JSON from HN story index")
        return []

    results: list[dict] = []
    for story_id in ids:
        item_url = f"{_API_BASE}/item/{story_id}.json"
        item_resp = http_get(item_url, timeout=timeout, user_agent=user_agent)
        if item_resp is None:
            continue
        try:
            data = item_resp.json() or {}
        except ValueError:
            continue

        title = data.get("title", "")
        url = data.get("url") or f"https://news.ycombinator.com/item?id={story_id}"
        ts = data.get("time")
        dt = (
            datetime.fromtimestamp(ts, tz=timezone.utc) if isinstance(ts, (int, float)) else None
        )
        score = data.get("score", 0)
        comments = data.get("descendants", 0)
        by = data.get("by", "")

        summary = f"{score} points \u00B7 {comments} comments \u00B7 submitted by {by}"
        results.append(
            normalize_item(
                title=title,
                url=url,
                source="Hacker News",
                published=dt,
                summary=summary,
                extra={
                    "score": score,
                    "comments": comments,
                    "hn_url": f"https://news.ycombinator.com/item?id={story_id}",
                },
            )
        )
    logger.info("  collected %d HN stor(y|ies)", len(results))
    return results
