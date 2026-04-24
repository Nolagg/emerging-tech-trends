"""YouTube channel scanner.

YouTube exposes a public Atom feed for every channel:
    https://www.youtube.com/feeds/videos.xml?channel_id=<CHANNEL_ID>

Users can configure channels by ID or by human-friendly URL (``@handle`` or
legacy ``/c/``, ``/user/``). This module resolves any URL to the underlying
channel ID by scraping the ``externalId`` / ``channelId`` metadata embedded in
the channel page's HTML.
"""

from __future__ import annotations

import logging
import re
from typing import Optional
from urllib.parse import urlparse

from ._common import (
    clean_summary,
    entry_datetime,
    http_get,
    is_recent,
    normalize_item,
    parse_feed,
)

_FEED_URL = "https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
_CHANNEL_ID_RE = re.compile(r'"(?:externalId|channelId)"\s*:\s*"(UC[A-Za-z0-9_-]{22})"')
_DIRECT_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")


def _extract_channel_id_from_url(
    url: str, *, timeout: int, user_agent: str, logger: logging.Logger
) -> Optional[str]:
    """Resolve any YouTube channel URL to its UC... channel ID."""
    if not url:
        return None
    # Already a bare channel ID
    if _DIRECT_ID_RE.match(url):
        return url

    parsed = urlparse(url)
    path = parsed.path or ""

    # https://www.youtube.com/channel/UCxxxx
    if path.startswith("/channel/"):
        candidate = path.split("/channel/", 1)[1].strip("/").split("/")[0]
        if _DIRECT_ID_RE.match(candidate):
            return candidate

    # For @handle, /c/name, /user/name we need to fetch the page and read the ID.
    logger.info("Resolving YouTube channel ID for %s", url)
    resp = http_get(url, timeout=timeout, user_agent=user_agent)
    if resp is None:
        logger.warning("Could not fetch %s to resolve channel ID", url)
        return None
    match = _CHANNEL_ID_RE.search(resp.text)
    if match:
        return match.group(1)
    logger.warning("Unable to locate channel ID in page %s", url)
    return None


def scan(config: dict, logger: logging.Logger) -> list[dict]:
    settings = config.get("settings", {})
    timeout = settings.get("request_timeout", 15)
    user_agent = settings.get("user_agent", "EmergingTechTrendsBot/1.0")
    recency_days = settings.get("recency_days", 7)
    max_items = settings.get("max_items_per_source", 10)

    results: list[dict] = []
    for channel in config.get("youtube_channels", []) or []:
        name = channel.get("name") or channel.get("url") or "YouTube channel"
        url = channel.get("url", "")
        cid = channel.get("channel_id") or _extract_channel_id_from_url(
            url, timeout=timeout, user_agent=user_agent, logger=logger
        )
        if not cid:
            logger.warning("Skipping YouTube channel '%s' - no channel ID", name)
            continue

        feed_url = _FEED_URL.format(cid=cid)
        logger.info("Fetching YouTube feed for %s", name)
        parsed = parse_feed(feed_url, timeout=timeout, user_agent=user_agent)
        if parsed is None or not parsed.entries:
            logger.warning("No videos retrieved for %s", name)
            continue

        count = 0
        for entry in parsed.entries:
            dt = entry_datetime(entry)
            if not is_recent(dt, recency_days):
                continue
            # Atom feeds from YouTube include media_description
            desc = ""
            media = entry.get("media_group") or {}
            if isinstance(media, dict):
                desc = media.get("media_description", "") or ""
            if not desc:
                desc = entry.get("summary", "")

            results.append(
                normalize_item(
                    title=entry.get("title", ""),
                    url=entry.get("link", ""),
                    source=f"YouTube - {name}",
                    published=dt,
                    summary=clean_summary(desc),
                    extra={"channel_id": cid},
                )
            )
            count += 1
            if count >= max_items:
                break
        logger.info("  collected %d video(s) from %s", count, name)
    return results
