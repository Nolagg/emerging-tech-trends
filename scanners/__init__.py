"""Scanner modules for the emerging-tech-trends project.

Each scanner module exposes a single `scan(config, logger) -> list[dict]`
function that returns a normalized list of items with the following keys:

    {
        "title":     str,         # headline / title
        "url":       str,         # permalink
        "source":    str,         # human-readable source name
        "published": datetime,    # publication datetime (UTC) or None
        "summary":   str,         # short description (may be empty)
        "extra":     dict,        # optional source-specific metadata
    }
"""

from . import (
    rss_scanner,
    hackernews_scanner,
    youtube_scanner,
    substack_scanner,
    linkedin_scanner,
)

__all__ = [
    "rss_scanner",
    "hackernews_scanner",
    "youtube_scanner",
    "substack_scanner",
    "linkedin_scanner",
]
