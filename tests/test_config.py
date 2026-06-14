from pathlib import Path

from telegram_news_bot.config import load_settings, load_source_config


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
    assert config.start_hour == 8
    assert config.end_hour == 22
    assert config.daily_max == 10


def test_load_settings_from_environment(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "@channel")
    monkeypatch.setenv("TELEGRAM_ADMIN_CHAT_ID", "123")

    settings = load_settings()

    assert settings.telegram_bot_token == "token"
    assert settings.telegram_channel_id == "@channel"
    assert settings.telegram_admin_chat_id == "123"
