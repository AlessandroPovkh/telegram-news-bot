# Telegram News Bot Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a runnable Telegram news bot that drafts and publishes 5 to 10 daily posts about music releases, synth news, and Alessandro Povkh updates.

**Architecture:** The bot is a focused Python package with structured candidate models, configurable sources, scoring, dedupe, editorial formatting, persistent SQLite storage, scheduling, Telegram publishing, and a CLI. External services are behind small adapters so core behavior is testable without network or Telegram credentials.

**Tech Stack:** Python 3.11+, pytest, PyYAML, feedparser, requests, python-dotenv, SQLite from the standard library.

---

## File Structure

- `pyproject.toml`: project metadata, dependencies, pytest config, CLI entry point.
- `.gitignore`: local Python, database, env, and cache files.
- `.env.example`: required deployment secrets.
- `README.md`: setup, dry-run, run, Telegram deployment, source configuration.
- `config/sources.example.yml`: editable source and editorial configuration.
- `telegram_news_bot/__init__.py`: package marker and version.
- `telegram_news_bot/__main__.py`: `python -m telegram_news_bot` entry point.
- `telegram_news_bot/models.py`: dataclasses and enums for candidates, scores, drafts, decisions.
- `telegram_news_bot/config.py`: environment and YAML configuration loading.
- `telegram_news_bot/sources.py`: RSS fetching and normalization helpers.
- `telegram_news_bot/scoring.py`: relevance/confidence scoring.
- `telegram_news_bot/dedupe.py`: duplicate fingerprinting and duplicate checks.
- `telegram_news_bot/editorial.py`: Russian post drafting and Telegram caption handling.
- `telegram_news_bot/storage.py`: SQLite persistence.
- `telegram_news_bot/scheduler.py`: daily slot creation and queue choice.
- `telegram_news_bot/telegram.py`: Telegram API client and admin actions.
- `telegram_news_bot/bot.py`: orchestration for collect, dry-run, publish, admin decisions.
- `telegram_news_bot/cli.py`: command-line interface.
- `tests/`: pytest coverage for each behavior-bearing module.

## Task 1: Project Scaffold

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `telegram_news_bot/__init__.py`
- Create: `tests/test_project_scaffold.py`

- [ ] **Step 1: Write the failing test**

```python
from importlib.metadata import version


def test_package_has_version():
    import telegram_news_bot

    assert telegram_news_bot.__version__ == version("telegram-news-bot")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_project_scaffold.py -v`
Expected: FAIL because `telegram_news_bot` package or package metadata does not exist.

- [ ] **Step 3: Write minimal implementation**

Create `pyproject.toml` with package metadata and dependencies, `.gitignore`, `.env.example`, and `telegram_news_bot/__init__.py` with `__version__`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_project_scaffold.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml .gitignore .env.example telegram_news_bot/__init__.py tests/test_project_scaffold.py
git commit -m "chore: scaffold Python project"
```

## Task 2: Models and Configuration

**Files:**
- Create: `telegram_news_bot/models.py`
- Create: `telegram_news_bot/config.py`
- Create: `config/sources.example.yml`
- Test: `tests/test_config.py`
- Test: `tests/test_models.py`

- [ ] **Step 1: Write failing tests**

```python
from pathlib import Path

from telegram_news_bot.config import load_settings, load_source_config
from telegram_news_bot.models import Candidate, CandidateKind


def test_candidate_requires_at_least_one_url():
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="New Release",
        urls={"bandcamp": "https://artist.bandcamp.com/album/new-release"},
    )

    assert candidate.primary_url == "https://artist.bandcamp.com/album/new-release"


def test_load_source_config_reads_editorial_keywords(tmp_path: Path):
    path = tmp_path / "sources.yml"
    path.write_text(
        "editorial:\\n"
        "  keywords: [lorn, warp, idm]\\n"
        "sources:\\n"
        "  music:\\n"
        "    - id: bandcamp-dark\\n"
        "      type: rss\\n"
        "      url: https://example.com/feed.xml\\n",
        encoding="utf-8",
    )

    config = load_source_config(path)

    assert config.editorial.keywords == ["lorn", "warp", "idm"]
    assert config.music_sources[0].id == "bandcamp-dark"


def test_load_settings_from_environment(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "token")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "@channel")
    monkeypatch.setenv("TELEGRAM_ADMIN_CHAT_ID", "123")

    settings = load_settings()

    assert settings.telegram_bot_token == "token"
    assert settings.telegram_channel_id == "@channel"
    assert settings.telegram_admin_chat_id == "123"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_config.py tests/test_models.py -v`
Expected: FAIL because models and config loaders are missing.

- [ ] **Step 3: Implement models and config loaders**

Define dataclasses for `Candidate`, `Score`, `DraftPost`, `SourceDefinition`, `EditorialConfig`, `SourceConfig`, and `Settings`. Load `.env` with python-dotenv and parse YAML using PyYAML.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_config.py tests/test_models.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/models.py telegram_news_bot/config.py config/sources.example.yml tests/test_config.py tests/test_models.py
git commit -m "feat: add models and configuration"
```

## Task 3: Scoring and Deduplication

**Files:**
- Create: `telegram_news_bot/scoring.py`
- Create: `telegram_news_bot/dedupe.py`
- Test: `tests/test_scoring.py`
- Test: `tests/test_dedupe.py`

- [ ] **Step 1: Write failing tests**

```python
from datetime import datetime, timezone

from telegram_news_bot.dedupe import fingerprint_candidate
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_scoring.py tests/test_dedupe.py -v`
Expected: FAIL because scoring and dedupe are missing.

- [ ] **Step 3: Implement scoring and fingerprinting**

Implement deterministic scoring from keywords, trusted sources, image, URLs, freshness, penalties, and Alessandro Povkh priority. Implement URL/title normalization for duplicate fingerprints.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_scoring.py tests/test_dedupe.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/scoring.py telegram_news_bot/dedupe.py tests/test_scoring.py tests/test_dedupe.py
git commit -m "feat: add relevance scoring and dedupe"
```

## Task 4: Editorial Drafting

**Files:**
- Create: `telegram_news_bot/editorial.py`
- Test: `tests/test_editorial.py`

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_editorial.py -v`
Expected: FAIL because editorial drafting is missing.

- [ ] **Step 3: Implement drafting and caption limits**

Implement deterministic Russian templates, HTML escaping, link labels, caption clipping, and text fallback flag.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_editorial.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/editorial.py tests/test_editorial.py
git commit -m "feat: add editorial post drafting"
```

## Task 5: Sources and Storage

**Files:**
- Create: `telegram_news_bot/sources.py`
- Create: `telegram_news_bot/storage.py`
- Test: `tests/test_sources.py`
- Test: `tests/test_storage.py`

- [ ] **Step 1: Write failing tests**

```python
from datetime import datetime, timezone

from telegram_news_bot.models import CandidateKind, SourceDefinition
from telegram_news_bot.sources import parse_rss_candidates
from telegram_news_bot.storage import Storage


def test_parse_rss_candidates_extracts_release_fields():
    xml = """<?xml version="1.0"?>
    <rss><channel><item>
      <title>Signal Noir - Rift Pressure</title>
      <link>https://example.com/release</link>
      <description>Dark IDM pressure from a new release.</description>
      <pubDate>Sun, 14 Jun 2026 12:00:00 +0000</pubDate>
    </item></channel></rss>"""
    source = SourceDefinition(
        id="bandcamp-dark",
        type="rss",
        url="https://example.com/feed.xml",
        kind=CandidateKind.RELEASE,
        tags=["idm"],
    )

    candidates = parse_rss_candidates(xml, source)

    assert candidates[0].title == "Signal Noir - Rift Pressure"
    assert candidates[0].primary_url == "https://example.com/release"
    assert candidates[0].kind == CandidateKind.RELEASE


def test_storage_persists_seen_and_published_items(tmp_path):
    store = Storage(tmp_path / "bot.sqlite")
    store.initialize()

    store.mark_seen("abc", "https://example.com/release")
    store.record_published("abc", "https://example.com/release", datetime.now(timezone.utc))

    reopened = Storage(tmp_path / "bot.sqlite")
    reopened.initialize()

    assert reopened.has_seen("abc")
    assert reopened.has_published("abc")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_sources.py tests/test_storage.py -v`
Expected: FAIL because source parsing and storage are missing.

- [ ] **Step 3: Implement RSS parsing and SQLite storage**

Use feedparser for RSS normalization. Use SQLite tables for `seen_items`, `published_items`, `rejected_items`, `drafts`, and `failures`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_sources.py tests/test_storage.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/sources.py telegram_news_bot/storage.py tests/test_sources.py tests/test_storage.py
git commit -m "feat: add sources and storage"
```

## Task 6: Scheduler, Telegram Client, and Orchestrator

**Files:**
- Create: `telegram_news_bot/scheduler.py`
- Create: `telegram_news_bot/telegram.py`
- Create: `telegram_news_bot/bot.py`
- Test: `tests/test_scheduler.py`
- Test: `tests/test_telegram.py`
- Test: `tests/test_bot.py`

- [ ] **Step 1: Write failing tests**

```python
from datetime import date, datetime, timezone

from telegram_news_bot.bot import BotRunner
from telegram_news_bot.models import Candidate, CandidateKind, DraftPost, Score
from telegram_news_bot.scheduler import choose_daily_posts, daily_slots
from telegram_news_bot.telegram import TelegramPublisher


class FakeTransport:
    def __init__(self):
        self.calls = []

    def post(self, method, payload):
        self.calls.append((method, payload))
        return {"ok": True, "result": {"message_id": 1}}


def test_daily_slots_respects_min_max():
    slots = daily_slots(date(2026, 6, 14), start_hour=10, end_hour=22, minimum=5, maximum=10)

    assert len(slots) == 10
    assert slots[0].hour == 10
    assert slots[-1].hour <= 22


def test_choose_daily_posts_prioritizes_publish_scores():
    candidates = [
        (Candidate(source_id="a", kind=CandidateKind.RELEASE, title="Skip", urls={"source": "https://e.com/1"}), Score(10, "skip", [])),
        (Candidate(source_id="b", kind=CandidateKind.RELEASE, title="Publish", urls={"source": "https://e.com/2"}), Score(95, "publish", [])),
    ]

    chosen = choose_daily_posts(candidates, maximum=5)

    assert [item.candidate.title for item in chosen] == ["Publish"]


def test_telegram_publisher_sends_photo_when_image_exists():
    transport = FakeTransport()
    publisher = TelegramPublisher("token", "@channel", transport=transport)
    draft = DraftPost(caption="caption", image_url="https://example.com/cover.jpg", source_url="https://example.com")

    publisher.publish(draft)

    assert transport.calls[0][0] == "sendPhoto"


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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `pytest tests/test_scheduler.py tests/test_telegram.py tests/test_bot.py -v`
Expected: FAIL because scheduler, Telegram client, and runner are missing.

- [ ] **Step 3: Implement scheduler, Telegram API wrapper, and runner**

Implement deterministic scheduling, fake-transport-friendly Telegram publishing, admin preview button payloads, and bot orchestration for dry-run and publishing.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest tests/test_scheduler.py tests/test_telegram.py tests/test_bot.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/scheduler.py telegram_news_bot/telegram.py telegram_news_bot/bot.py tests/test_scheduler.py tests/test_telegram.py tests/test_bot.py
git commit -m "feat: add scheduler telegram publisher and runner"
```

## Task 7: CLI and Documentation

**Files:**
- Create: `telegram_news_bot/cli.py`
- Create: `telegram_news_bot/__main__.py`
- Create: `README.md`
- Test: `tests/test_cli.py`

- [ ] **Step 1: Write failing tests**

```python
from telegram_news_bot.cli import build_parser


def test_cli_has_dry_run_and_run_commands():
    parser = build_parser()

    dry_run = parser.parse_args(["dry-run", "--sources", "config/sources.example.yml"])
    run = parser.parse_args(["run", "--sources", "config/sources.example.yml"])

    assert dry_run.command == "dry-run"
    assert run.command == "run"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL because CLI is missing.

- [ ] **Step 3: Implement CLI and README**

Implement `dry-run`, `collect`, `run`, and `send-preview` command shells. Document setup, BotFather, channel admin rights, `.env`, source config, dry-run, and deployment.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/cli.py telegram_news_bot/__main__.py README.md tests/test_cli.py
git commit -m "feat: add cli and documentation"
```

## Task 8: Full Verification

**Files:**
- Modify as needed based on verification failures.

- [ ] **Step 1: Run full test suite**

Run: `pytest -v`
Expected: all tests PASS.

- [ ] **Step 2: Run dry-run CLI against sample config**

Run: `python -m telegram_news_bot dry-run --sources config/sources.example.yml --sample`
Expected: prints at least one drafted Russian post and does not require Telegram credentials.

- [ ] **Step 3: Check git status**

Run: `git status --short`
Expected: clean after final commit.

- [ ] **Step 4: Commit verification fixes if any**

```bash
git add .
git commit -m "test: complete bot verification"
```

Only commit if files changed during verification fixes.

---

## Self-Review

Spec coverage:

- Runnable bot application code: Tasks 1, 6, 7.
- Setup instructions: Task 7.
- Sample source configuration: Task 2.
- Automated core tests: Tasks 1 through 8.
- Dry-run collection and draft generation: Tasks 6 and 7.
- Telegram publishing and admin preview flow: Task 6.
- Schedule logic targeting 5 to 10 posts per day: Task 6.
- Music releases, synth news, and Alessandro Povkh priority: Tasks 2 through 6.
- Links, optional cover art, and Russian journalistic text: Task 4.

Red-flag scan: no TBD markers or open implementation gaps remain in the plan.

Type consistency: the plan uses `Candidate`, `CandidateKind`, `EditorialConfig`, `Score`, `DraftPost`, `SourceDefinition`, `BotRunner`, and `TelegramPublisher` consistently across tasks.
