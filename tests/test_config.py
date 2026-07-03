from pathlib import Path

from telegram_news_bot.config import load_settings, load_source_config
from telegram_news_bot.models import ContentCategory


def test_load_source_config_reads_editorial_keywords(tmp_path: Path):
    path = tmp_path / "sources.yml"
    path.write_text(
        "editorial:\n"
        "  keywords: [lorn, warp, idm]\n"
        "sources:\n"
        "  music:\n"
        "    - id: bandcamp-dark\n"
        "      type: rss\n"
        "      url: https://example.com/feed.xml\n",
        encoding="utf-8",
    )

    config = load_source_config(path)

    assert config.editorial.keywords == ["lorn", "warp", "idm"]
    assert config.music_sources[0].id == "bandcamp-dark"
    assert config.start_hour == 10
    assert config.end_hour == 22
    assert config.daily_min == 0
    assert config.daily_max == 6
    assert config.schedule_timezone == "Europe/Rome"


def test_load_source_config_reads_schedule_timezone(tmp_path: Path):
    path = tmp_path / "sources.yml"
    path.write_text(
        "schedule:\n"
        "  timezone: Europe/Rome\n"
        "sources:\n"
        "  music:\n"
        "    - id: bandcamp-dark\n"
        "      type: rss\n"
        "      url: https://example.com/feed.xml\n",
        encoding="utf-8",
    )

    config = load_source_config(path)

    assert config.schedule_timezone == "Europe/Rome"


def test_load_source_config_reads_categories_and_watchlist(tmp_path: Path):
    path = tmp_path / "sources.yml"
    path.write_text(
        "editorial:\n"
        "  keywords: [idm, bass]\n"
        "  watched_artists: [Skee Mask, Alessandro Povkh]\n"
        "  watched_labels: [Ilian Tape, Warp]\n"
        "sources:\n"
        "  music:\n"
        "    - id: bandcamp-daily\n"
        "      type: rss\n"
        "      url: https://daily.bandcamp.com/feed\n"
        "      kind: release\n"
        "      category: release\n"
        "      tags: [bandcamp, electronic]\n"
        "  shows:\n"
        "    - id: ra-podcast\n"
        "      type: rss\n"
        "      url: https://ra.co/xml/podcast.xml\n"
        "      kind: mix_or_radio\n"
        "      category: podcast\n"
        "      tags: [podcast, mix]\n",
        encoding="utf-8",
    )

    config = load_source_config(path)

    assert config.editorial.watched_artists == ["Skee Mask", "Alessandro Povkh"]
    assert config.editorial.watched_labels == ["Ilian Tape", "Warp"]
    assert config.music_sources[0].category.value == "release"
    assert config.show_sources[0].category.value == "podcast"


def test_load_source_config_defaults_synth_news_category_to_gear(tmp_path: Path):
    path = tmp_path / "sources.yml"
    path.write_text(
        "sources:\n"
        "  synth:\n"
        "    - id: synth-news\n"
        "      type: rss\n"
        "      url: https://www.synthtopia.com/feed/\n"
        "      kind: synth_news\n",
        encoding="utf-8",
    )

    config = load_source_config(path)

    assert config.synth_sources[0].category == ContentCategory.GEAR


def test_sources_example_loads_with_valid_categories():
    config = load_source_config(Path("config/sources.example.yml"))

    assert config.synth_sources[0].category == ContentCategory.GEAR
    assert config.show_sources[0].id == "ra-podcast"
    assert config.show_sources[0].category == ContentCategory.PODCAST
    assert config.editorial.watched_artists
    assert config.editorial.watched_labels


def test_example_config_contains_autonomous_editorial_sources():
    config = load_source_config(Path("config/sources.example.yml"))
    source_ids = {
        source.id
        for source in (
            config.music_sources
            + config.synth_sources
            + config.alessandro_sources
            + config.show_sources
        )
    }

    assert "bandcamp-daily" in source_ids
    assert "ra-podcast" in source_ids
    assert "xlr8r" in source_ids
    assert "fact" in source_ids
    assert "the-quietus" in source_ids


def test_load_settings_from_environment(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "@channel")
    monkeypatch.setenv("TELEGRAM_ADMIN_CHAT_ID", "123")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("OPENAI_MODEL", "gpt-test")

    settings = load_settings()

    assert settings.telegram_bot_token == "token"
    assert settings.telegram_channel_id == "@channel"
    assert settings.telegram_admin_chat_id == "123"
    assert settings.openai_api_key == "sk-test"
    assert settings.openai_model == "gpt-test"


def test_load_settings_uses_default_openai_model(monkeypatch):
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    settings = load_settings()

    assert settings.openai_model == "gpt-5.5"
