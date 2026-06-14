from __future__ import annotations

from html import escape
from typing import Dict, Iterable, List

from telegram_news_bot.models import Candidate, CandidateKind, DraftPost, Score


PHOTO_CAPTION_LIMIT = 1024

LINK_LABELS = {
    "bandcamp": "Bandcamp",
    "spotify": "Spotify",
    "apple_music": "Apple Music",
    "youtube": "YouTube",
    "soundcloud": "SoundCloud",
    "source": "Source",
}


def draft_post(candidate: Candidate, score: Score) -> DraftPost:
    if candidate.kind == CandidateKind.SYNTH_NEWS:
        caption = _synth_caption(candidate)
    else:
        caption = _release_caption(candidate, score)

    clipped = _clip(caption, PHOTO_CAPTION_LIMIT if candidate.image_url else 4096)
    return DraftPost(
        caption=clipped,
        image_url=candidate.image_url,
        source_url=candidate.primary_url,
        as_text=not bool(candidate.image_url),
    )


def _release_caption(candidate: Candidate, score: Score) -> str:
    artist = candidate.artist or _artist_from_title(candidate.title)
    title = candidate.title
    release_title = _release_title(candidate.title, artist)
    if artist and not title.lower().startswith(artist.lower()):
        heading = "{} - {}".format(artist, title)
    else:
        heading = title

    label = " на {}".format(candidate.label) if candidate.label else ""
    tags = _tag_phrase(candidate.tags)
    sentence = (
        "{} выпускает {}{}: плотная электроника с акцентом на фактуру, низкое "
        "давление и кинематографичный саунд-дизайн."
    ).format(artist or "Артист", release_title, label)
    if tags:
        sentence += " По тегам это близко к {}.".format(tags)
    if "alessandro-povkh-priority" in score.reasons:
        sentence += " Для канала это приоритетный материал Alessandro Povkh."

    return "<b>{}</b>\n\n{}\n\nСлушать: {}".format(
        escape(heading),
        escape(sentence),
        _format_links(candidate.urls, release=True),
    )


def _synth_caption(candidate: Candidate) -> str:
    sentence = (
        "Новая деталь для продюсеров электронной музыки и саунд-дизайнеров. "
        "В фокусе практическая польза для студии: тембр, контроль и пространство "
        "для экспериментальной электроники."
    )
    return "<b>{}</b>\n\n{}\n\nИсточник: {}".format(
        escape(candidate.title),
        escape(sentence),
        escape(candidate.primary_url),
    )


def _format_links(urls: Dict[str, str], release: bool) -> str:
    ordered_keys = ("bandcamp", "spotify", "apple_music", "youtube", "soundcloud", "source")
    parts: List[str] = []
    for key in ordered_keys:
        url = urls.get(key)
        if not url:
            continue
        label = LINK_LABELS.get(key, key.replace("_", " ").title())
        if release and key == "source":
            label = "Source"
        parts.append('<a href="{}">{}</a>'.format(escape(url, quote=True), escape(label)))
    return " | ".join(parts)


def _artist_from_title(title: str) -> str:
    if " - " in title:
        return title.split(" - ", 1)[0].strip()
    return ""


def _release_title(title: str, artist: str) -> str:
    if artist and title.lower().startswith(artist.lower()):
        remainder = title[len(artist) :].strip()
        if remainder.startswith("-"):
            return remainder[1:].strip()
    return title


def _tag_phrase(tags: Iterable[str]) -> str:
    useful = [tag for tag in tags if tag]
    return ", ".join(useful[:3])


def _clip(value: str, limit: int) -> str:
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."
