from __future__ import annotations

import hashlib
import re
from urllib.parse import urlsplit, urlunsplit

from telegram_news_bot.models import Candidate


def fingerprint_candidate(candidate: Candidate) -> str:
    normalized_url = _normalize_url(candidate.primary_url) if candidate.urls else ""
    if normalized_url:
        raw = "{}:{}".format(candidate.kind.value, normalized_url)
    else:
        raw = "{}:{}:{}".format(
            candidate.kind.value,
            _normalize_text(candidate.artist or ""),
            _normalize_text(candidate.title),
        )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    path = re.sub(r"/+$", "", parts.path)
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, "", ""))


def _normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
