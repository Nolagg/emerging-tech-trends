"""Shared helpers used by individual scanner modules."""

from __future__ import annotations

import html
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import feedparser
import requests


def http_get(
    url: str,
    *,
    timeout: int = 15,
    user_agent: str = "EmergingTechTrendsBot/1.0",
    allow_redirects: bool = True,
) -> requests.Response | None:
    """Perform a GET request with a friendly User-Agent and basic error handling.

    Returns the Response on success or ``None`` on failure.
    """
    headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    try:
        resp = requests.get(
            url,
            headers=headers,
            timeout=timeout,
            allow_redirects=allow_redirects,
        )
        if resp.status_code >= 400:
            return None
        return resp
    except requests.RequestException:
        return None


def parse_feed(
    url: str,
    *,
    timeout: int = 15,
    user_agent: str = "EmergingTechTrendsBot/1.0",
) -> feedparser.FeedParserDict | None:
    """Fetch a feed URL and parse it with feedparser.

    We fetch via ``requests`` first so we can control the User-Agent and timeout
    (feedparser's internal fetcher doesn't expose a timeout).
    """
    resp = http_get(url, timeout=timeout, user_agent=user_agent)
    if resp is None:
        return None
    parsed = feedparser.parse(resp.content)
    # ``bozo`` is set when the feed has XML issues; we still return it because
    # feedparser often recovers useful entries.
    return parsed


def entry_datetime(entry: Any) -> datetime | None:
    """Best-effort extraction of a UTC datetime from a feedparser entry."""
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        parsed = getattr(entry, key, None) or (
            entry.get(key) if isinstance(entry, dict) else None
        )
        if parsed:
            try:
                return datetime.fromtimestamp(time.mktime(parsed), tz=timezone.utc)
            except (TypeError, ValueError, OverflowError):
                continue
    return None


_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def clean_summary(raw: str | None, *, max_len: int = 280) -> str:
    """Strip HTML, collapse whitespace, and truncate a feed summary."""
    if not raw:
        return ""
    text = _TAG_RE.sub("", raw)
    text = html.unescape(text)
    text = _WS_RE.sub(" ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "\u2026"
    return text


def is_recent(dt: datetime | None, recency_days: int) -> bool:
    """Return True if ``dt`` falls within the configured recency window.

    ``recency_days <= 0`` disables the filter.
    """
    if recency_days <= 0:
        return True
    if dt is None:
        # When we can't tell, keep the item - better to include than drop.
        return True
    cutoff = datetime.now(tz=timezone.utc) - timedelta(days=recency_days)
    return dt >= cutoff


def normalize_item(
    *,
    title: str,
    url: str,
    source: str,
    published: datetime | None,
    summary: str = "",
    extra: dict | None = None,
) -> dict:
    """Produce a normalized item dict used throughout the pipeline."""
    return {
        "title": (title or "").strip() or "(untitled)",
        "url": url or "",
        "source": source,
        "published": published,
        "summary": summary or "",
        "extra": extra or {},
    }
