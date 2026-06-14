from telegram_news_bot.dedupe import fingerprint_candidate
from telegram_news_bot.models import Candidate, CandidateKind


def test_fingerprint_normalizes_url_and_title():
    first = Candidate(
        source_id="a",
        kind=CandidateKind.RELEASE,
        title="Artist - Release",
        artist="Artist",
        urls={"bandcamp": "https://example.com/release?utm_source=x"},
    )
    second = Candidate(
        source_id="b",
        kind=CandidateKind.RELEASE,
        title="artist release",
        artist="artist",
        urls={"bandcamp": "https://example.com/release"},
    )

    assert fingerprint_candidate(first) == fingerprint_candidate(second)
