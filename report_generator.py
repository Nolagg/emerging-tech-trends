"""Build the daily Markdown briefing report from the scanners' output."""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable


def _format_date_header(dt: datetime) -> str:
    return dt.strftime("%A, %B %d, %Y")


def _format_item_datetime(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def _sort_items(items: Iterable[dict]) -> list[dict]:
    """Sort items by publication date descending; undated items go last."""
    def key(item: dict):
        dt = item.get("published")
        return (
            0 if dt is not None else 1,
            -(dt.timestamp() if dt is not None else 0),
        )
    return sorted(items, key=key)


def _count_trends(items: Iterable[dict], keywords: list[str]) -> list[tuple[str, int, list[dict]]]:
    """For each keyword, count how many items mention it (title or summary).

    Returns a list of (keyword, count, matching_items) sorted by count desc.
    Only keywords with at least 2 matches are considered "emerging".
    """
    items = list(items)
    results: list[tuple[str, int, list[dict]]] = []
    for kw in keywords or []:
        pattern = re.compile(r"\b" + re.escape(kw) + r"\b", re.IGNORECASE)
        matches = [
            it
            for it in items
            if pattern.search(it.get("title", ""))
            or pattern.search(it.get("summary", ""))
        ]
        if len(matches) >= 2:
            results.append((kw, len(matches), matches))
    results.sort(key=lambda t: (-t[1], t[0].lower()))
    return results


def _extract_top_terms(items: Iterable[dict], *, limit: int = 10) -> list[tuple[str, int]]:
    """Very small heuristic to surface frequently mentioned capitalized terms.

    This is a lightweight fallback signal that runs alongside the configured
    ``trend_keywords``. It tokenizes titles, drops stopwords, and counts
    capitalized multi-letter tokens.
    """
    stopwords = {
        "The", "And", "For", "With", "From", "This", "That", "How", "Why",
        "What", "Who", "When", "Your", "Its", "Will", "New", "Has", "Have",
        "Not", "You", "Are", "Was", "Were", "But", "Into", "Over", "Under",
        "After", "Before", "About", "Than", "Then", "Here", "There",
    }
    counter: Counter[str] = Counter()
    token_re = re.compile(r"\b[A-Z][A-Za-z0-9]{2,}\b")
    for it in items:
        for tok in token_re.findall(it.get("title", "")):
            if tok in stopwords:
                continue
            counter[tok] += 1
    return [(t, c) for t, c in counter.most_common(limit) if c >= 2]


def _render_item(item: dict) -> str:
    """Render a single item as a Markdown bullet."""
    title = item.get("title", "").strip() or "(untitled)"
    url = item.get("url", "").strip()
    dt_str = _format_item_datetime(item.get("published"))
    summary = item.get("summary", "").strip()

    if url:
        headline = f"[{title}]({url})"
    else:
        headline = title

    line = f"- **{headline}**"
    meta_bits = []
    if dt_str:
        meta_bits.append(dt_str)
    if meta_bits:
        separator = " \u00B7 "
        line += "  \n  _" + separator.join(meta_bits) + "_"
    if summary:
        line += "  \n  " + summary
    return line


def _render_section(
    heading: str,
    items: list[dict],
    *,
    group_by_source: bool = False,
    empty_message: str = "_No items collected for this section._",
) -> str:
    lines: list[str] = [f"## {heading}", ""]
    if not items:
        lines.append(empty_message)
        lines.append("")
        return "\n".join(lines)

    if group_by_source:
        by_source: dict[str, list[dict]] = {}
        for it in items:
            by_source.setdefault(it.get("source", "Unknown"), []).append(it)
        for source_name in sorted(by_source.keys(), key=str.lower):
            lines.append(f"### {source_name}")
            lines.append("")
            for it in _sort_items(by_source[source_name]):
                lines.append(_render_item(it))
            lines.append("")
    else:
        for it in _sort_items(items):
            lines.append(_render_item(it))
        lines.append("")

    return "\n".join(lines)


def build_report(
    *,
    buckets: dict[str, list[dict]],
    config: dict,
    generated_at: datetime | None = None,
) -> str:
    """Assemble the final Markdown document as a single string.

    ``buckets`` maps section name -> list of normalized items. Expected keys:
        news, hackernews, youtube, substack, linkedin, custom
    """
    generated_at = generated_at or datetime.now(tz=timezone.utc)
    all_items: list[dict] = []
    for items in buckets.values():
        all_items.extend(items)

    keywords = config.get("trend_keywords", []) or []
    trends = _count_trends(all_items, keywords)
    top_terms = _extract_top_terms(all_items)

    total_items = len(all_items)
    source_counts = Counter(it.get("source", "Unknown") for it in all_items)

    lines: list[str] = []
    lines.append(f"# Emerging Tech Trends \u2014 Daily Briefing")
    lines.append("")
    lines.append(f"**Date:** {_format_date_header(generated_at)}  ")
    lines.append(f"**Generated at:** {generated_at.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  ")
    lines.append(f"**Total items collected:** {total_items} from {len(source_counts)} source(s)")
    lines.append("")
    lines.append("---")
    lines.append("")

    # --- Emerging themes ---------------------------------------------------
    lines.append("## Emerging Themes")
    lines.append("")
    if trends:
        lines.append("Keywords surfacing across multiple sources today:")
        lines.append("")
        lines.append("| Theme | Mentions | Example headlines |")
        lines.append("|-------|---------:|-------------------|")
        for kw, count, matches in trends[:10]:
            samples = matches[:2]
            sample_md = "; ".join(
                f"[{m['title'][:70]}]({m['url']})" if m.get("url") else m["title"][:70]
                for m in samples
            )
            lines.append(f"| **{kw}** | {count} | {sample_md} |")
        lines.append("")
    else:
        lines.append("_No configured keyword crossed the multi-source threshold today._")
        lines.append("")

    if top_terms:
        lines.append("Additional frequently-mentioned terms (heuristic):")
        lines.append("")
        lines.append(", ".join(f"`{t}` ({c})" for t, c in top_terms))
        lines.append("")

    lines.append("---")
    lines.append("")

    # --- Sections ----------------------------------------------------------
    section_order = [
        ("Tech News Outlets", buckets.get("news", []), True),
        ("Hacker News", buckets.get("hackernews", []), False),
        ("YouTube - Trending Tech Channels", buckets.get("youtube", []), True),
        ("Substack Newsletters", buckets.get("substack", []), True),
        ("LinkedIn Thought Leaders", buckets.get("linkedin", []), True),
        ("Custom Feeds", buckets.get("custom", []), True),
    ]

    for heading, items, grouped in section_order:
        lines.append(_render_section(heading, items, group_by_source=grouped))
        lines.append("---")
        lines.append("")

    lines.append(
        "_Report generated by the [emerging-tech-trends]"
        "(https://github.com/Nolagg/emerging-tech-trends) scanner._"
    )
    lines.append("")
    return "\n".join(lines)


def write_report(
    report: str,
    *,
    output_dir: str | Path,
    generated_at: datetime | None = None,
) -> Path:
    """Write ``report`` to ``<output_dir>/<YYYY-MM-DD>.md`` and return the path."""
    generated_at = generated_at or datetime.now(tz=timezone.utc)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"{generated_at.strftime('%Y-%m-%d')}.md"
    path.write_text(report, encoding="utf-8")
    return path
