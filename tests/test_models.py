from telegram_news_bot.models import Candidate, CandidateKind


def test_candidate_requires_at_least_one_url():
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="New Release",
        urls={"bandcamp": "https://artist.bandcamp.com/album/new-release"},
    )

    assert candidate.primary_url == "https://artist.bandcamp.com/album/new-release"
