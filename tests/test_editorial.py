from telegram_news_bot.editorial import draft_post
from telegram_news_bot.models import Candidate, CandidateKind, Score


def test_release_draft_contains_russian_journalistic_text_and_links():
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="Rift Pressure",
        artist="Signal Noir",
        label="Fictional Warp",
        tags=["idm", "bass"],
        urls={
            "bandcamp": "https://example.com/bandcamp",
            "spotify": "https://example.com/spotify",
        },
        image_url="https://example.com/cover.jpg",
    )
    score = Score(total=91, priority="publish", reasons=["keyword:idm"])

    draft = draft_post(candidate, score)

    assert draft.image_url == "https://example.com/cover.jpg"
    assert "<b>Signal Noir - Rift Pressure</b>" in draft.caption
    assert "Слушать:" in draft.caption
    assert "Bandcamp" in draft.caption
    assert "Spotify" in draft.caption
    assert len(draft.caption) <= 1024


def test_synth_news_draft_uses_source_link():
    candidate = Candidate(
        source_id="gear",
        kind=CandidateKind.SYNTH_NEWS,
        title="New granular synth announced",
        urls={"source": "https://example.com/synth"},
        summary="A compact granular instrument for experimental sound design.",
    )
    score = Score(total=72, priority="review", reasons=["keyword:synth"])

    draft = draft_post(candidate, score)

    assert "Источник:" in draft.caption
    assert "https://example.com/synth" in draft.caption
