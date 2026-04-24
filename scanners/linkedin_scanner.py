"""LinkedIn thought-leader scanner.

LinkedIn does not publish an official public RSS feed for personal posts and
its HTML is heavily guarded against scraping, so by default this scanner just
lists the configured profiles in the final report so readers can visit them.

If the user provides a third-party RSS bridge URL (e.g., rss.app, rsshub.app)
under the ``rss`` key of a profile entry, the scanner will ingest that feed
and surface the latest posts in the report.
"""

from __future__ import annotations

import logging

from ._common import (
    clean_summary,
    entry_datetime,
    is_recent,
    normalize_item,
    parse_feed,
)


def scan(config: dict, logger: logging.Logger) -> list[dict]:
    settings = config.get("settings", {})
    timeout = settings.get("request_timeout", 15)
    user_agent = settings.get("user_agent", "EmergingTechTrendsBot/1.0")
    recency_days = settings.get("recency_days", 7)
    max_items = settings.get("max_items_per_source", 10)

    results: list[dict] = []
    for profile in config.get("linkedin_profiles", []) or []:
        name = profile.get("name") or "LinkedIn profile"
        profile_url = profile.get("profile_url", "")
        rss_url = profile.get("rss")

        if rss_url:
            logger.info("Fetching LinkedIn RSS bridge for %s", name)
            parsed = parse_feed(rss_url, timeout=timeout, user_agent=user_agent)
            if parsed is None or not parsed.entries:
                logger.warning("No entries retrieved from RSS bridge for %s", name)
                # Fall through to profile-only entry below
            else:
                count = 0
                for entry in parsed.entries:
                    dt = entry_datetime(entry)
                    if not is_recent(dt, recency_days):
                        continue
                    results.append(
                        normalize_item(
                            title=entry.get("title", ""),
                            url=entry.get("link", profile_url),
                            source=f"LinkedIn - {name}",
                            published=dt,
                            summary=clean_summary(
                                entry.get("summary") or entry.get("description")
                            ),
                            extra={"profile_url": profile_url},
                        )
                    )
                    count += 1
                    if count >= max_items:
                        break
                logger.info("  collected %d post(s) from %s", count, name)
                continue

        # No RSS bridge - emit a single reference entry so the profile shows
        # up in the report.
        logger.info(
            "No RSS bridge for %s; adding profile reference entry", name
        )
        results.append(
            normalize_item(
                title=f"{name} on LinkedIn",
                url=profile_url,
                source=f"LinkedIn - {name}",
                published=None,
                summary=(
                    "No public RSS feed available for this profile. Visit the "
                    "profile link to see the latest posts."
                ),
                extra={"profile_url": profile_url, "reference_only": True},
            )
        )
    return results
