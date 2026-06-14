from datetime import date, datetime

from telegram_news_bot.models import Candidate, CandidateKind, Score
from telegram_news_bot.scheduler import choose_daily_posts, daily_slots, due_post_allowance


def test_daily_slots_respects_min_max():
    slots = daily_slots(date(2026, 6, 14), start_hour=10, end_hour=22, minimum=5, maximum=10)

    assert len(slots) == 10
    assert slots[0].hour == 10
    assert slots[-1].hour <= 22


def test_daily_slots_spread_ten_posts_evenly_from_8_to_22():
    slots = daily_slots(date(2026, 6, 14), start_hour=8, end_hour=22, minimum=5, maximum=10)

    assert len(slots) == 10
    assert slots[0] == datetime(2026, 6, 14, 8, 0)
    assert slots[-1] == datetime(2026, 6, 14, 22, 0)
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
        end_hour=22,
        daily_max=10,
        already_published=1,
    )

    assert allowance == 1


def test_choose_daily_posts_prioritizes_publish_scores():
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
    ]

    chosen = choose_daily_posts(candidates, maximum=5)

    assert [item.candidate.title for item in chosen] == ["Publish"]
