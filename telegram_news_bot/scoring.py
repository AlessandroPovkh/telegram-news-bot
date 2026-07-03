from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from telegram_news_bot.models import Candidate, EditorialConfig, Score


PUBLISH_THRESHOLD = 80
REVIEW_THRESHOLD = 50


def score_candidate(candidate: Candidate, editorial: EditorialConfig) -> Score:
    total = 0
    reasons: List[str] = []
    searchable = _searchable_text(candidate)

    for keyword in editorial.keywords:
        if keyword.lower() in searchable:
            total += 20
            reasons.append("keyword:{}".format(keyword.lower()))

    if candidate.source_id in editorial.trusted_sources:
        total += 15
        reasons.append("trusted-source:{}".format(candidate.source_id))

    if candidate.label and _contains(candidate.label, editorial.trusted_labels):
        total += 10
        reasons.append("trusted-label:{}".format(candidate.label))

    watched_artist = _matched_option(searchable, editorial.watched_artists)
    if watched_artist:
        total += 35
        reasons.append("watched-artist:{}".format(watched_artist))

    watched_label = _matched_option(searchable, editorial.watched_labels)
    if watched_label:
        total += 25
        reasons.append("watched-label:{}".format(watched_label))

    if candidate.urls:
        total += 15
        reasons.append("has-link")
    else:
        total -= 40
        reasons.append("missing-link")

    if candidate.image_url:
        total += 10
        reasons.append("has-image")

    if _is_fresh(candidate):
        total += 10
        reasons.append("fresh")

    if _is_alessandro_povkh(candidate, editorial):
        total += 35
        reasons.append("alessandro-povkh-priority")

    if _has_generic_penalty(searchable):
        total -= 30
        reasons.append("generic-mainstream-penalty")

    if _has_generic_edm_penalty(searchable):
        total -= 45
        reasons.append("generic-edm-penalty")

    total = max(0, min(total, 100))
    if total >= PUBLISH_THRESHOLD:
        priority = "publish"
    elif total >= REVIEW_THRESHOLD:
        priority = "review"
    else:
        priority = "skip"
    return Score(total=total, priority=priority, reasons=reasons)


def _searchable_text(candidate: Candidate) -> str:
    parts = [
        candidate.title,
        candidate.artist or "",
        candidate.label or "",
        candidate.summary or "",
        " ".join(candidate.tags),
    ]
    return " ".join(parts).lower()


def _contains(value: str, options: List[str]) -> bool:
    lower = value.lower()
    return any(option.lower() in lower for option in options)


def _matched_option(searchable: str, options: List[str]) -> str:
    for option in options:
        if option.lower() in searchable:
            return option
    return ""


def _is_fresh(candidate: Candidate) -> bool:
    if candidate.published_at is None:
        return False
    published_at = candidate.published_at
    if published_at.tzinfo is None:
        published_at = published_at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - published_at).days <= 21


def _is_alessandro_povkh(candidate: Candidate, editorial: EditorialConfig) -> bool:
    searchable = _searchable_text(candidate)
    return any(name.lower() in searchable for name in editorial.alessandro_povkh_names)


def _has_generic_penalty(searchable: str) -> bool:
    generic_terms = ("mainstream pop", "bright pop", "celebrity", "viral dance")
    return any(term in searchable for term in generic_terms)


def _has_generic_edm_penalty(searchable: str) -> bool:
    generic_terms = (
        "celebrity dj",
        "festival anthem",
        "viral",
        "mainstage",
        "big room",
        "edm anthem",
        "chart-topping",
    )
    return any(term in searchable for term in generic_terms)
