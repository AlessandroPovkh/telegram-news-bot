from datetime import date, datetime
from zoneinfo import ZoneInfo

from telegram_news_bot.models import Candidate, CandidateKind, ContentCategory, Score
from telegram_news_bot.scheduler import (
    choose_balanced_daily_posts,
    choose_daily_posts,
    daily_slots,
    due_post_allowance,
)


def test_daily_slots_respects_min_max():
    slots = daily_slots(date(2026, 6, 14), start_hour=10, end_hour=22, minimum=5, maximum=10)

    assert len(slots) == 10
    assert slots[0].hour == 10
    assert slots[-1].hour <= 22


def test_daily_slots_spread_ten_posts_evenly_from_8_to_20():
    slots = daily_slots(date(2026, 6, 14), start_hour=8, end_hour=20, minimum=8, maximum=10)

    assert len(slots) == 10
    assert slots[0] == datetime(2026, 6, 14, 8, 0)
    assert slots[-1] == datetime(2026, 6, 14, 20, 0)
    gaps = [
        int((right - left).total_seconds() // 60)
        for left, right in zip(slots, slots[1:])
    ]
    assert max(gaps) - min(gaps) <= 1


def test_due_post_allowance_counts_elapsed_even_slots():
    now = datetime(2026, 6, 14, 9, 34)

    allowance = due_post_allowance(
        now,
        start_hour=8,
        end_hour=20,
        daily_max=10,
        already_published=1,
    )

    assert allowance == 1


def test_due_post_allowance_accepts_timezone_aware_moscow_time():
    now = datetime(2026, 6, 14, 9, 34, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=8,
        end_hour=20,
        daily_max=10,
        already_published=1,
    )

    assert allowance == 1


def test_due_post_allowance_does_not_backfill_missed_slots_at_once():
    now = datetime(2026, 6, 14, 18, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=8,
        end_hour=20,
        daily_max=10,
        already_published=0,
    )

    assert allowance == 1


def test_due_post_allowance_waits_for_minimum_spacing_after_recent_post():
    now = datetime(2026, 6, 14, 18, 10, tzinfo=ZoneInfo("Europe/Moscow"))
    last_published_at = datetime(2026, 6, 14, 18, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=8,
        end_hour=20,
        daily_max=10,
        already_published=1,
        last_published_at=last_published_at,
        minimum_spacing_minutes=60,
    )

    assert allowance == 0


def test_due_post_allowance_waits_two_hours_after_recent_post():
    now = datetime(2026, 7, 2, 12, 30, tzinfo=ZoneInfo("Europe/Moscow"))
    last_published_at = datetime(2026, 7, 2, 11, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=10,
        end_hour=22,
        daily_max=6,
        already_published=1,
        last_published_at=last_published_at,
        minimum_spacing_minutes=120,
    )

    assert allowance == 0


def test_due_post_allowance_allows_next_two_hour_slot():
    now = datetime(2026, 7, 2, 13, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    last_published_at = datetime(2026, 7, 2, 11, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=10,
        end_hour=22,
        daily_max=6,
        already_published=1,
        last_published_at=last_published_at,
        minimum_spacing_minutes=120,
    )

    assert allowance == 1


def test_due_post_allowance_does_not_publish_stale_missed_slot():
    now = datetime(2026, 6, 14, 22, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    last_published_at = datetime(2026, 6, 14, 20, 30, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=8,
        end_hour=20,
        daily_max=10,
        already_published=9,
        last_published_at=last_published_at,
        minimum_spacing_minutes=60,
    )

    assert allowance == 0


def test_choose_daily_posts_prioritizes_publish_scores_only():
    candidates = [
        (
            Candidate(
                source_id="a",
                kind=CandidateKind.RELEASE,
                title="Skip",
                urls={"source": "https://e.com/1"},
            ),
            Score(10, "skip", []),
        ),
        (
            Candidate(
                source_id="b",
                kind=CandidateKind.RELEASE,
                title="Publish",
                urls={"source": "https://e.com/2"},
            ),
            Score(95, "publish", []),
        ),
        (
            Candidate(
                source_id="c",
                kind=CandidateKind.SYNTH_NEWS,
                title="Review",
                urls={"source": "https://e.com/3"},
            ),
            Score(60, "review", []),
        ),
    ]

    chosen = choose_daily_posts(candidates, maximum=5)

    assert [item.candidate.title for item in chosen] == ["Publish"]


def test_choose_daily_posts_prefers_non_gear_when_scores_are_close():
    gear_candidate = Candidate(
        source_id="synth-news",
        kind=CandidateKind.GEAR,
        category=ContentCategory.GEAR,
        title="Plugin update",
        urls={"source": "https://example.com/gear"},
    )
    release_candidate = Candidate(
        source_id="bandcamp-daily",
        kind=CandidateKind.RELEASE,
        category=ContentCategory.RELEASE,
        title="Leftfield release",
        urls={"source": "https://example.com/release"},
    )

    chosen = choose_balanced_daily_posts(
        [
            (gear_candidate, Score(92, "publish", [])),
            (release_candidate, Score(88, "publish", [])),
        ],
        maximum=1,
    )

    assert chosen[0].candidate.title == "Leftfield release"
