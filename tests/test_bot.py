from telegram_news_bot.bot import BotRunner
from telegram_news_bot.models import Candidate, CandidateKind, DraftPost, EditorialConfig
from telegram_news_bot.storage import Storage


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


class FakePublisher:
    def __init__(self):
        self.published = []

    def publish(self, draft):
        self.published.append(draft)
        return {"ok": True}


def test_bot_runner_approves_stored_admin_draft(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    draft = DraftPost(caption="<b>Approved</b>", source_url="https://example.com/release")
    store.save_draft("abc", draft)
    publisher = FakePublisher()
    runner = BotRunner([], EditorialConfig(), storage=store, publisher=publisher)

    approved = runner.approve("abc")

    assert approved == draft
    assert publisher.published == [draft]
    assert store.has_published("abc")
