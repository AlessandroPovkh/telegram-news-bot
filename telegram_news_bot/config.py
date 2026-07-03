from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Union

import yaml
from dotenv import load_dotenv

from telegram_news_bot.ai_editorial import DEFAULT_OPENAI_MODEL
from telegram_news_bot.models import (
    CandidateKind,
    ContentCategory,
    EditorialConfig,
    Settings,
    SourceConfig,
    SourceDefinition,
)


DEFAULT_CATEGORY_BY_KIND = {
    CandidateKind.RELEASE: ContentCategory.RELEASE,
    CandidateKind.SYNTH_NEWS: ContentCategory.GEAR,
    CandidateKind.ARTIST_UPDATE: ContentCategory.ARTIST_UPDATE,
    CandidateKind.LABEL_NEWS: ContentCategory.LABEL_NEWS,
    CandidateKind.MIX_OR_RADIO: ContentCategory.MIX_OR_RADIO,
    CandidateKind.PODCAST: ContentCategory.PODCAST,
    CandidateKind.SCENE_NEWS: ContentCategory.SCENE_NEWS,
    CandidateKind.GEAR: ContentCategory.GEAR,
}


def load_settings(env_path: Optional[Union[str, Path]] = None) -> Settings:
    load_dotenv(dotenv_path=env_path)
    return Settings(
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        telegram_channel_id=os.getenv("TELEGRAM_CHANNEL_ID", ""),
        telegram_admin_chat_id=os.getenv("TELEGRAM_ADMIN_CHAT_ID", ""),
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        database_path=os.getenv("DATABASE_PATH", "telegram_news_bot.sqlite3"),
        openai_model=os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL),
    )


def load_source_config(path: Union[str, Path]) -> SourceConfig:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    editorial_raw = raw.get("editorial", {})
    sources_raw = raw.get("sources", {})
    schedule_raw = raw.get("schedule", {})

    editorial = EditorialConfig(
        keywords=list(editorial_raw.get("keywords", [])),
        trusted_labels=list(editorial_raw.get("trusted_labels", [])),
        trusted_sources=list(editorial_raw.get("trusted_sources", [])),
        alessandro_povkh_names=list(
            editorial_raw.get("alessandro_povkh_names", ["Alessandro Povkh"])
        ),
        watched_artists=list(editorial_raw.get("watched_artists", [])),
        watched_labels=list(editorial_raw.get("watched_labels", [])),
    )

    return SourceConfig(
        editorial=editorial,
        music_sources=_load_sources(sources_raw.get("music", []), CandidateKind.RELEASE),
        synth_sources=_load_sources(sources_raw.get("synth", []), CandidateKind.SYNTH_NEWS),
        alessandro_sources=_load_sources(
            sources_raw.get("alessandro_povkh", []),
            CandidateKind.ARTIST_UPDATE,
        ),
        show_sources=_load_sources(sources_raw.get("shows", []), CandidateKind.MIX_OR_RADIO),
        daily_min=int(schedule_raw.get("daily_min", 0)),
        daily_max=int(schedule_raw.get("daily_max", 6)),
        start_hour=int(schedule_raw.get("start_hour", 10)),
        end_hour=int(schedule_raw.get("end_hour", 22)),
        schedule_timezone=str(schedule_raw.get("timezone", "Europe/Rome")),
    )


def _load_sources(items: Iterable[Dict[str, Any]], default_kind: CandidateKind) -> List[SourceDefinition]:
    sources: List[SourceDefinition] = []
    for item in items:
        kind_value = item.get("kind", default_kind.value)
        kind = CandidateKind(kind_value)
        category_value = item.get("category")
        category = (
            ContentCategory(category_value)
            if category_value is not None
            else DEFAULT_CATEGORY_BY_KIND[kind]
        )
        sources.append(
            SourceDefinition(
                id=str(item["id"]),
                type=str(item.get("type", "rss")),
                url=str(item["url"]),
                kind=kind,
                category=category,
                tags=list(item.get("tags", [])),
                label=item.get("label"),
            )
        )
    return sources
