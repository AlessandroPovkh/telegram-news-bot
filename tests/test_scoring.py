from datetime import datetime, timezone

from telegram_news_bot.models import Candidate, CandidateKind, EditorialConfig
from telegram_news_bot.scoring import score_candidate


def test_alessandro_povkh_release_gets_priority_boost():
    candidate = Candidate(
        source_id="artist",
        kind=CandidateKind.RELEASE,
        title="Alessandro Povkh - New Signal",
        artist="Alessandro Povkh",
        tags=["idm", "dark electronic"],
        urls={"bandcamp": "https://example.com/alessandro-povkh-new-signal"},
        image_url="https://example.com/cover.jpg",
        published_at=datetime.now(timezone.utc),
    )
    editorial = EditorialConfig(
        keywords=["idm", "dark electronic", "warp", "lorn"],
        trusted_labels=["warp"],
        trusted_sources=["artist"],
        alessandro_povkh_names=["Alessandro Povkh"],
    )

    score = score_candidate(candidate, editorial)

    assert score.priority == "publish"
    assert score.total >= 90
    assert "alessandro-povkh-priority" in score.reasons


def test_unrelated_item_goes_below_review_threshold():
    candidate = Candidate(
        source_id="mainstream",
        kind=CandidateKind.RELEASE,
        title="Bright Pop Single",
        tags=["pop"],
        urls={"source": "https://example.com/pop"},
    )
    editorial = EditorialConfig(keywords=["idm", "warp"], trusted_labels=[], trusted_sources=[])

    score = score_candidate(candidate, editorial)

    assert score.priority == "skip"
