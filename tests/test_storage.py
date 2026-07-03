from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from telegram_news_bot.models import DraftPost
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


def test_storage_counts_published_items_for_day(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    published_at = datetime(2026, 6, 14, 12, 0, tzinfo=timezone.utc)

    store.record_published("abc", "https://example.com/release", published_at)

    assert store.count_published_on(published_at.date()) == 1


def test_storage_counts_published_items_for_moscow_day(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    published_at = datetime(2026, 6, 13, 21, 30, tzinfo=timezone.utc)

    store.record_published("abc", "https://example.com/release", published_at)

    assert store.count_published_on(date(2026, 6, 14), ZoneInfo("Europe/Moscow")) == 1
    assert store.count_published_on(date(2026, 6, 13), ZoneInfo("Europe/Moscow")) == 0


def test_storage_returns_latest_published_at(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    older = datetime(2026, 6, 14, 10, 0, tzinfo=timezone.utc)
    newer = datetime(2026, 6, 14, 12, 30, tzinfo=timezone.utc)

    store.record_published("older", "https://example.com/older", older)
    store.record_published("newer", "https://example.com/newer", newer)

    assert store.latest_published_at() == newer


def test_storage_persists_draft_posts(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    draft = DraftPost(
        caption="<b>Draft</b>",
        source_url="https://example.com/release",
        image_url="https://example.com/cover.jpg",
    )

    store.save_draft("abc", draft)

    reopened = Storage(tmp_path / "bot.sqlite")
    reopened.initialize()
    loaded = reopened.get_draft("abc")

    assert loaded == draft
