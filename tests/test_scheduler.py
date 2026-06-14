from datetime import date

from telegram_news_bot.models import Candidate, CandidateKind, Score
from telegram_news_bot.scheduler import choose_daily_posts, daily_slots


def test_daily_slots_respects_min_max():
    slots = daily_slots(date(2026, 6, 14), start_hour=10, end_hour=22, minimum=5, maximum=10)

    assert len(slots) == 10
    assert slots[0].hour == 10
    assert slots[-1].hour <= 22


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
