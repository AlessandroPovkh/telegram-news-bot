from telegram_news_bot.bot import BotRunner
from telegram_news_bot.dedupe import fingerprint_candidate
from telegram_news_bot.models import (
    Candidate,
    CandidateKind,
    DraftPost,
    EditorialConfig,
    SourceConfig,
    SourceDefinition,
)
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
        self.previews = []

    def publish(self, draft):
        self.published.append(draft)
        return {"ok": True}

    def send_admin_preview(self, fingerprint, draft, score_total):
        self.previews.append((fingerprint, draft, score_total))
        return {"ok": True}


class FailingPreviewPublisher(FakePublisher):
    def send_admin_preview(self, fingerprint, draft, score_total):
        raise RuntimeError("Telegram API sendMessage failed: Bad Request: chat not found")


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


def test_bot_runner_cycle_publishes_and_sends_reviews_in_one_scoring_pass(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidates = [
        Candidate(
            source_id="trusted",
            kind=CandidateKind.RELEASE,
            title="Alessandro Povkh - New Signal",
            artist="Alessandro Povkh",
            tags=["idm", "dark electronic"],
            urls={"source": "https://example.com/publish"},
            image_url="https://example.com/cover.jpg",
        ),
        Candidate(
            source_id="trusted",
            kind=CandidateKind.SYNTH_NEWS,
            title="Granular synth update",
            tags=["synth"],
            urls={"source": "https://example.com/review"},
        ),
    ]
    editorial = EditorialConfig(
        keywords=["idm", "dark electronic", "synth"],
        trusted_sources=["trusted"],
        alessandro_povkh_names=["Alessandro Povkh"],
    )
    runner = BotRunner(candidates, editorial, storage=store, publisher=publisher)

    published, reviews = runner.run_cycle(maximum=10)

    assert len(published) == 1
    assert reviews == 1
    assert len(publisher.previews) == 1


def test_bot_runner_does_not_mark_publishable_items_beyond_due_allowance_as_seen(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidates = [
        Candidate(
            source_id="trusted",
            kind=CandidateKind.RELEASE,
            title="Alessandro Povkh - First",
            artist="Alessandro Povkh",
            tags=["idm", "dark electronic"],
            urls={"source": "https://example.com/first"},
            image_url="https://example.com/first.jpg",
        ),
        Candidate(
            source_id="trusted",
            kind=CandidateKind.RELEASE,
            title="Alessandro Povkh - Second",
            artist="Alessandro Povkh",
            tags=["idm", "dark electronic"],
            urls={"source": "https://example.com/second"},
            image_url="https://example.com/second.jpg",
        ),
    ]
    editorial = EditorialConfig(
        keywords=["idm", "dark electronic"],
        trusted_sources=["trusted"],
        alessandro_povkh_names=["Alessandro Povkh"],
    )
    runner = BotRunner(candidates, editorial, storage=store, publisher=publisher)

    runner.run_cycle(maximum=1)

    assert store.has_seen(fingerprint_candidate(candidates[0]))
    assert not store.has_seen(fingerprint_candidate(candidates[1]))


def test_bot_runner_source_collection_continues_when_one_source_fails(monkeypatch):
    good = SourceDefinition(
        id="good",
        type="rss",
        url="https://example.com/good.xml",
        kind=CandidateKind.RELEASE,
    )
    bad = SourceDefinition(
        id="bad",
        type="rss",
        url="https://example.com/missing.xml",
        kind=CandidateKind.RELEASE,
    )
    candidate = Candidate(
        source_id="good",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        urls={"source": "https://example.com/release"},
    )

    def fake_collect_source(source):
        if source.id == "bad":
            raise RuntimeError("source failed")
        return [candidate]

    monkeypatch.setattr("telegram_news_bot.bot.collect_source", fake_collect_source)
    config = SourceConfig(editorial=EditorialConfig(), music_sources=[bad, good])

    runner = BotRunner.from_source_config(config)

    assert runner.candidates == [candidate]


def test_bot_runner_collects_show_sources(monkeypatch):
    show = SourceDefinition(
        id="ra-podcast",
        type="rss",
        url="https://example.com/show.xml",
        kind=CandidateKind.MIX_OR_RADIO,
    )
    candidate = Candidate(
        source_id="ra-podcast",
        kind=CandidateKind.MIX_OR_RADIO,
        title="RA.1063 - Deep mix",
        urls={"source": "https://example.com/mix"},
    )

    def fake_collect_source(source):
        assert source == show
        return [candidate]

    monkeypatch.setattr("telegram_news_bot.bot.collect_source", fake_collect_source)
    config = SourceConfig(editorial=EditorialConfig(), show_sources=[show])

    runner = BotRunner.from_source_config(config)

    assert runner.candidates == [candidate]


def test_bot_runner_records_preview_failure_without_crashing(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.SYNTH_NEWS,
        title="Granular synth update",
        tags=["synth"],
        urls={"source": "https://example.com/review"},
    )
    editorial = EditorialConfig(keywords=["synth"], trusted_sources=["trusted"])
    runner = BotRunner(
        [candidate],
        editorial,
        storage=store,
        publisher=FailingPreviewPublisher(),
    )

    published, reviews = runner.run_cycle(maximum=10)

    assert published == []
    assert reviews == 0
