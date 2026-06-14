from datetime import datetime, timezone

from telegram_news_bot.storage import Storage


def test_storage_persists_seen_and_published_items(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()

    store.mark_seen("abc", "https://example.com/release")
    store.record_published("abc", "https://example.com/release", datetime.now(timezone.utc))

    reopened = Storage(tmp_path / "bot.sqlite")
    reopened.initialize()

    assert reopened.has_seen("abc")
    assert reopened.has_published("abc")
