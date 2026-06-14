from telegram_news_bot.bot import BotRunner
from telegram_news_bot.models import Candidate, CandidateKind


def test_bot_runner_dry_run_returns_drafts_without_publishing():
    candidate = Candidate(
        source_id="manual",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        tags=["idm"],
        urls={"source": "https://example.com/release"},
    )
    runner = BotRunner.from_candidates([candidate])

    drafts = runner.dry_run()

    assert len(drafts) == 1
    assert "Signal Noir" in drafts[0].caption
