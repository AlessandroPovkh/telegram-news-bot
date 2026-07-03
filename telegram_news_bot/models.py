from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional


class CandidateKind(str, Enum):
    RELEASE = "release"
    SYNTH_NEWS = "synth_news"
    ARTIST_UPDATE = "artist_update"
    LABEL_NEWS = "label_news"
    MIX_OR_RADIO = "mix_or_radio"
    PODCAST = "podcast"
    SCENE_NEWS = "scene_news"
    GEAR = "gear"


class ContentCategory(str, Enum):
    RELEASE = "release"
    LABEL_NEWS = "label_news"
    MIX_OR_RADIO = "mix_or_radio"
    PODCAST = "podcast"
    SCENE_NEWS = "scene_news"
    GEAR = "gear"
    ARTIST_UPDATE = "artist_update"


@dataclass(frozen=True)
class Candidate:
    source_id: str
    kind: CandidateKind
    title: str
    urls: Dict[str, str]
    artist: Optional[str] = None
    label: Optional[str] = None
    tags: List[str] = field(default_factory=list)
    image_url: Optional[str] = None
    published_at: Optional[datetime] = None
    summary: Optional[str] = None
    category: ContentCategory = ContentCategory.RELEASE

    @property
    def primary_url(self) -> str:
        for key in ("bandcamp", "spotify", "apple_music", "youtube", "soundcloud", "source"):
            value = self.urls.get(key)
            if value:
                return value
        return next(iter(self.urls.values()))


@dataclass(frozen=True)
class Score:
    total: int
    priority: str
    reasons: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class DraftPost:
    caption: str
    source_url: str
    image_url: Optional[str] = None
    as_text: bool = False


@dataclass(frozen=True)
class EditorialConfig:
    keywords: List[str] = field(default_factory=list)
    trusted_labels: List[str] = field(default_factory=list)
    trusted_sources: List[str] = field(default_factory=list)
    alessandro_povkh_names: List[str] = field(default_factory=lambda: ["Alessandro Povkh"])
    watched_artists: List[str] = field(default_factory=list)
    watched_labels: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class SourceDefinition:
    id: str
    type: str
    url: str
    kind: CandidateKind = CandidateKind.RELEASE
    tags: List[str] = field(default_factory=list)
    label: Optional[str] = None
    category: ContentCategory = ContentCategory.RELEASE


@dataclass(frozen=True)
class SourceConfig:
    editorial: EditorialConfig
    music_sources: List[SourceDefinition] = field(default_factory=list)
    synth_sources: List[SourceDefinition] = field(default_factory=list)
    alessandro_sources: List[SourceDefinition] = field(default_factory=list)
    show_sources: List[SourceDefinition] = field(default_factory=list)
    daily_min: int = 0
    daily_max: int = 6
    start_hour: int = 10
    end_hour: int = 22
    schedule_timezone: str = "Europe/Rome"


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    telegram_channel_id: str
    telegram_admin_chat_id: str
    openai_api_key: Optional[str] = None
    database_path: str = "telegram_news_bot.sqlite3"
    openai_model: str = "gpt-5.5"
