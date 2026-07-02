from __future__ import annotations

from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional

import feedparser
import requests

from telegram_news_bot.models import Candidate, SourceDefinition


def fetch_rss_text(url: str, timeout: int = 20) -> str:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.text


def parse_rss_candidates(xml: str, source: SourceDefinition) -> List[Candidate]:
    feed = feedparser.parse(xml)
    candidates: List[Candidate] = []
    for entry in feed.entries:
        title = _get(entry, "title") or "Untitled"
        link = _get(entry, "link")
        if not link:
            continue
        candidate = Candidate(
            source_id=source.id,
            kind=source.kind,
            category=source.category,
            title=title,
            artist=_artist_from_title(title),
            label=source.label,
            tags=list(source.tags),
            urls={"source": link},
            image_url=_entry_image(entry),
            published_at=_entry_datetime(entry),
            summary=_get(entry, "summary") or _get(entry, "description"),
        )
        candidates.append(candidate)
    return candidates


def collect_source(source: SourceDefinition) -> List[Candidate]:
    if source.type != "rss":
        raise ValueError("unsupported source type: {}".format(source.type))
    return parse_rss_candidates(fetch_rss_text(source.url), source)


def _get(entry: object, name: str) -> Optional[str]:
    value = getattr(entry, name, None)
    if value is None and isinstance(entry, dict):
        value = entry.get(name)
    return str(value).strip() if value else None


def _artist_from_title(title: str) -> Optional[str]:
    if " - " not in title:
        return None
    return title.split(" - ", 1)[0].strip()


def _entry_datetime(entry: object) -> Optional[datetime]:
    published = _get(entry, "published") or _get(entry, "updated")
    if not published:
        return None
    try:
        parsed = parsedate_to_datetime(published)
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _entry_image(entry: object) -> Optional[str]:
    media_content = getattr(entry, "media_content", None)
    if media_content:
        first = media_content[0]
        if isinstance(first, dict) and first.get("url"):
            return str(first["url"])
    links = getattr(entry, "links", [])
    for link in links:
        if isinstance(link, dict) and str(link.get("type", "")).startswith("image/"):
            return str(link.get("href"))
    return None
