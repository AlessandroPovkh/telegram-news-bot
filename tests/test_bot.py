import sqlite3

from telegram_news_bot.bot import BotRunner
from telegram_news_bot.dedupe import fingerprint_candidate
from telegram_news_bot.models import (
    Candidate,
    CandidateKind,
    ContentCategory,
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


class FakeEditorialWriter:
    def __init__(self):
        self.calls = []

    def write(self, candidate, score):
        self.calls.append((candidate.title, score.total))
        return "AI заметка о {} с коротким редакционным мнением.".format(candidate.title)


class FailingEditorialWriter:
    def write(self, candidate, score):
        raise RuntimeError("OpenAI timeout")


class SkippingEditorialWriter:
    def evaluate(self, candidate, score):
        from telegram_news_bot.ai_editorial import EditorialDecision
        return EditorialDecision("skip", "scene_news", "too generic", "")


class FirstSkipThenPublishWriter:
    def __init__(self):
        self.calls = []

    def evaluate(self, candidate, score):
        from telegram_news_bot.ai_editorial import EditorialDecision

        self.calls.append(candidate.title)
        if candidate.title.endswith("First"):
            return EditorialDecision("skip", "release", "not distinctive enough", "")
        return EditorialDecision(
            "publish",
            "release",
            "fits",
            "AI заметка о втором релизе с плотным редакционным фокусом.",
        )


class FailingGatekeeperWriter:
    def evaluate(self, candidate, score):
        raise RuntimeError("invalid gatekeeper response")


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


def test_bot_runner_uses_ai_editorial_writer_for_dry_run_drafts():
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        tags=["idm"],
        urls={"source": "https://example.com/release"},
    )
    editorial = EditorialConfig(keywords=["idm"], trusted_sources=["trusted"])
    writer = FakeEditorialWriter()
    runner = BotRunner([candidate], editorial, editorial_writer=writer)

    drafts = runner.dry_run()

    assert writer.calls == [("Signal Noir - Rift Pressure", 50)]
    assert "AI заметка о Signal Noir - Rift Pressure" in drafts[0].caption
    assert "плотная электроника" not in drafts[0].caption
    assert "Слушать:" in drafts[0].caption


def test_bot_runner_uses_ai_editorial_writer_only_for_auto_published_drafts(tmp_path):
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
    writer = FakeEditorialWriter()
    runner = BotRunner(
        candidates,
        editorial,
        storage=store,
        publisher=publisher,
        editorial_writer=writer,
    )

    published, reviews = runner.run_cycle(maximum=10)

    assert len(published) == 1
    assert reviews == 0
    assert writer.calls == [
        ("Alessandro Povkh - New Signal", 100),
    ]
    assert "AI заметка о Alessandro Povkh - New Signal" in publisher.published[0].caption
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidates[1]))


def test_bot_runner_falls_back_and_records_ai_editorial_failure(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        tags=["idm"],
        urls={"source": "https://example.com/release"},
    )
    editorial = EditorialConfig(keywords=["idm"], trusted_sources=["trusted"])
    runner = BotRunner(
        [candidate],
        editorial,
        storage=store,
        editorial_writer=FailingEditorialWriter(),
    )

    drafts = runner.dry_run()

    assert "плотная электроника" in drafts[0].caption
    with sqlite3.connect(str(store.path)) as connection:
        rows = connection.execute("SELECT error, url FROM failures").fetchall()
    assert rows == [
        (
            "AI editorial Signal Noir - Rift Pressure failed: OpenAI timeout",
            "https://example.com/release",
        )
    ]


def test_bot_runner_cycle_publishes_publish_items_and_skips_reviews_without_admin_preview(tmp_path):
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
    assert reviews == 0
    assert len(publisher.published) == 1
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidates[1]))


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


def test_run_cycle_skips_review_priority_in_autonomous_mode(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.SCENE_NEWS,
        category=ContentCategory.SCENE_NEWS,
        title="Interesting but uncertain scene item",
        tags=["idm"],
        urls={"source": "https://example.com/scene"},
    )
    editorial = EditorialConfig(keywords=["idm"], trusted_sources=["trusted"])
    runner = BotRunner([candidate], editorial, storage=store, publisher=publisher)

    published, reviews = runner.run_cycle(maximum=1)

    assert published == []
    assert reviews == 0
    assert publisher.published == []
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidate))


def test_run_cycle_does_not_publish_ai_skipped_candidate(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.SCENE_NEWS,
        category=ContentCategory.SCENE_NEWS,
        title="Generic EDM promo",
        tags=["idm", "bass"],
        urls={"source": "https://example.com/news"},
        image_url="https://example.com/news.jpg",
    )
    runner = BotRunner(
        [candidate],
        EditorialConfig(keywords=["idm", "bass"], trusted_sources=["trusted"]),
        storage=store,
        publisher=publisher,
        editorial_writer=SkippingEditorialWriter(),
    )

    published, reviews = runner.run_cycle(maximum=1)

    assert published == []
    assert reviews == 0
    assert publisher.published == []
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidate))


def test_run_cycle_does_not_publish_when_ai_gatekeeper_fails(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.RELEASE,
        category=ContentCategory.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        tags=["idm", "bass"],
        urls={"source": "https://example.com/release"},
        image_url="https://example.com/release.jpg",
    )
    runner = BotRunner(
        [candidate],
        EditorialConfig(keywords=["idm", "bass"], trusted_sources=["trusted"]),
        storage=store,
        publisher=publisher,
        editorial_writer=FailingGatekeeperWriter(),
    )

    published, reviews = runner.run_cycle(maximum=1)

    assert published == []
    assert reviews == 0
    assert publisher.published == []
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidate))
    with sqlite3.connect(str(store.path)) as connection:
        rows = connection.execute("SELECT error, url FROM failures").fetchall()
    assert rows == [
        (
            "AI editorial Signal Noir - Rift Pressure failed: invalid gatekeeper response",
            "https://example.com/release",
        )
    ]


def test_run_cycle_tries_next_publish_candidate_when_ai_skips_first(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidates = [
        Candidate(
            source_id="trusted",
            kind=CandidateKind.RELEASE,
            category=ContentCategory.RELEASE,
            title="Alessandro Povkh - First",
            artist="Alessandro Povkh",
            tags=["idm", "bass"],
            urls={"source": "https://example.com/first"},
            image_url="https://example.com/first.jpg",
        ),
        Candidate(
            source_id="trusted",
            kind=CandidateKind.RELEASE,
            category=ContentCategory.RELEASE,
            title="Alessandro Povkh - Second",
            artist="Alessandro Povkh",
            tags=["idm", "bass"],
            urls={"source": "https://example.com/second"},
            image_url="https://example.com/second.jpg",
        ),
    ]
    writer = FirstSkipThenPublishWriter()
    runner = BotRunner(
        candidates,
        EditorialConfig(
            keywords=["idm", "bass"],
            trusted_sources=["trusted"],
            alessandro_povkh_names=["Alessandro Povkh"],
        ),
        storage=store,
        publisher=publisher,
        editorial_writer=writer,
    )

    published, reviews = runner.run_cycle(maximum=1)

    assert len(published) == 1
    assert reviews == 0
    assert writer.calls == ["Alessandro Povkh - First", "Alessandro Povkh - Second"]
    assert len(publisher.published) == 1
    assert "AI заметка о втором релизе" in publisher.published[0].caption
    assert store.has_seen(fingerprint_candidate(candidates[0]))
    assert store.has_published(fingerprint_candidate(candidates[1]))


def test_publish_auto_queue_does_not_publish_when_ai_gatekeeper_fails(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.RELEASE,
        category=ContentCategory.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        tags=["idm", "bass"],
        urls={"source": "https://example.com/release"},
        image_url="https://example.com/release.jpg",
    )
    runner = BotRunner(
        [candidate],
        EditorialConfig(keywords=["idm", "bass"], trusted_sources=["trusted"]),
        storage=store,
        publisher=publisher,
        editorial_writer=FailingGatekeeperWriter(),
    )

    published = runner.publish_auto_queue(maximum=1)

    assert published == []
    assert publisher.published == []
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidate))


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


def test_bot_runner_skips_review_item_without_calling_admin_preview(tmp_path):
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
    assert store.has_seen(fingerprint_candidate(candidate))


def test_send_review_previews_skips_ai_rejected_review_candidate(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.SYNTH_NEWS,
        title="Granular synth update",
        tags=["synth"],
        urls={"source": "https://example.com/review"},
    )
    runner = BotRunner(
        [candidate],
        EditorialConfig(keywords=["synth"], trusted_sources=["trusted"]),
        storage=store,
        publisher=publisher,
        editorial_writer=SkippingEditorialWriter(),
    )

    reviews = runner.send_review_previews()

    assert reviews == 0
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidate))


def test_send_review_previews_skips_when_ai_gatekeeper_fails(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()
    publisher = FakePublisher()
    candidate = Candidate(
        source_id="trusted",
        kind=CandidateKind.SYNTH_NEWS,
        title="Granular synth update",
        tags=["synth"],
        urls={"source": "https://example.com/review"},
    )
    runner = BotRunner(
        [candidate],
        EditorialConfig(keywords=["synth"], trusted_sources=["trusted"]),
        storage=store,
        publisher=publisher,
        editorial_writer=FailingGatekeeperWriter(),
    )

    reviews = runner.send_review_previews()

    assert reviews == 0
    assert publisher.previews == []
    assert store.has_seen(fingerprint_candidate(candidate))
