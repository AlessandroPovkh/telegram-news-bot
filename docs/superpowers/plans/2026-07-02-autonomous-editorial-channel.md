# Autonomous Editorial Channel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an autonomous Telegram editorial channel that posts confident electronic music items every two hours and silently skips uncertain material.

**Architecture:** Keep the existing RSS collector and runner, but add category/watchlist metadata, stricter scoring, an AI gatekeeper/writer, and queue balancing before publishing. The `run` command remains launchd-driven and wakes often, while the scheduler enforces the two-hour editorial cadence.

**Tech Stack:** Python 3.9, pytest, feedparser, requests, PyYAML, SQLite, OpenAI Responses API, launchd on macOS.

---

## File Structure

- Modify `telegram_news_bot/models.py`: add `ContentCategory`, category fields on candidates/sources, and artist/label watchlist config dataclasses.
- Modify `telegram_news_bot/config.py`: load new schedule defaults, category fields, and watchlist entries from YAML.
- Modify `telegram_news_bot/sources.py`: preserve category/tags from source definitions and improve RSS extraction for richer summaries/images.
- Modify `telegram_news_bot/scoring.py`: add watchlist boosts, category-specific penalties, EDM/mainstream penalties, and autonomous `publish/skip` behavior.
- Modify `telegram_news_bot/ai_editorial.py`: upgrade from writer-only to gatekeeper/writer with structured publish/skip decisions.
- Modify `telegram_news_bot/bot.py`: call AI gatekeeper before publishing, skip uncertain items, and choose only confident publish items.
- Modify `telegram_news_bot/scheduler.py`: default to two-hour spacing and stale-slot behavior.
- Modify `telegram_news_bot/cli.py`: use `MINIMUM_POST_SPACING_MINUTES = 120`, window defaults, and production-safe run behavior.
- Modify `telegram_news_bot/storage.py`: store category metadata for published/draft items when available and support migrations.
- Modify `telegram_news_bot/editorial.py`: adjust captions for categories other than release/synth news.
- Modify `config/sources.example.yml`: add verified RSS sources, watchlist examples, 2-hour schedule, and category tags.
- Modify `README.md`: document autonomous operation, watchlist config, and production restart.
- Modify tests under `tests/`: add focused regression tests per task.

## Task 1: Two-Hour Schedule Defaults

**Files:**
- Modify: `telegram_news_bot/scheduler.py`
- Modify: `telegram_news_bot/cli.py`
- Modify: `telegram_news_bot/config.py`
- Modify: `telegram_news_bot/models.py`
- Modify: `config/sources.example.yml`
- Test: `tests/test_scheduler.py`
- Test: `tests/test_cli.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write failing scheduler tests**

Add to `tests/test_scheduler.py`:

```python
def test_due_post_allowance_waits_two_hours_after_recent_post():
    now = datetime(2026, 7, 2, 12, 30, tzinfo=ZoneInfo("Europe/Moscow"))
    last_published_at = datetime(2026, 7, 2, 11, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=10,
        end_hour=22,
        daily_max=6,
        already_published=1,
        last_published_at=last_published_at,
        minimum_spacing_minutes=120,
    )

    assert allowance == 0


def test_due_post_allowance_allows_next_two_hour_slot():
    now = datetime(2026, 7, 2, 13, 0, tzinfo=ZoneInfo("Europe/Moscow"))
    last_published_at = datetime(2026, 7, 2, 11, 0, tzinfo=ZoneInfo("Europe/Moscow"))

    allowance = due_post_allowance(
        now,
        start_hour=10,
        end_hour=22,
        daily_max=6,
        already_published=1,
        last_published_at=last_published_at,
        minimum_spacing_minutes=120,
    )

    assert allowance == 1
```

- [ ] **Step 2: Write failing config/CLI default tests**

Update `tests/test_config.py::test_load_source_config_reads_editorial_keywords` expected defaults:

```python
assert config.start_hour == 10
assert config.end_hour == 22
assert config.daily_min == 0
assert config.daily_max == 6
```

Update `tests/test_cli.py::test_run_command_calculates_due_posts_in_moscow_time`:

```python
assert captured["minimum_spacing_minutes"] == 120
```

- [ ] **Step 3: Run tests to verify failures**

Run:

```bash
python3 -m pytest tests/test_scheduler.py tests/test_config.py tests/test_cli.py -q
```

Expected: FAIL because current defaults are `8/20/8/10` and CLI spacing is `60`.

- [ ] **Step 4: Implement schedule defaults**

In `telegram_news_bot/models.py`, change `SourceConfig` defaults:

```python
daily_min: int = 0
daily_max: int = 6
start_hour: int = 10
end_hour: int = 22
```

In `telegram_news_bot/config.py`, change schedule fallback values:

```python
daily_min=int(schedule_raw.get("daily_min", 0)),
daily_max=int(schedule_raw.get("daily_max", 6)),
start_hour=int(schedule_raw.get("start_hour", 10)),
end_hour=int(schedule_raw.get("end_hour", 22)),
```

In `telegram_news_bot/cli.py`, change:

```python
MINIMUM_POST_SPACING_MINUTES = 120
```

Update `config/sources.example.yml`:

```yaml
schedule:
  daily_min: 0
  daily_max: 6
  start_hour: 10
  end_hour: 22
```

- [ ] **Step 5: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_scheduler.py tests/test_config.py tests/test_cli.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add telegram_news_bot/scheduler.py telegram_news_bot/cli.py telegram_news_bot/config.py telegram_news_bot/models.py config/sources.example.yml tests/test_scheduler.py tests/test_config.py tests/test_cli.py
git commit -m "feat: schedule autonomous posts every two hours"
```

## Task 2: Content Categories And Watchlist Config

**Files:**
- Modify: `telegram_news_bot/models.py`
- Modify: `telegram_news_bot/config.py`
- Modify: `telegram_news_bot/sources.py`
- Modify: `config/sources.example.yml`
- Test: `tests/test_models.py`
- Test: `tests/test_config.py`
- Test: `tests/test_sources.py`

- [ ] **Step 1: Write failing model/config tests**

Add to `tests/test_config.py`:

```python
def test_load_source_config_reads_categories_and_watchlist(tmp_path: Path):
    path = tmp_path / "sources.yml"
    path.write_text(
        "editorial:\n"
        "  keywords: [idm, bass]\n"
        "  watched_artists: [Skee Mask, Alessandro Povkh]\n"
        "  watched_labels: [Ilian Tape, Warp]\n"
        "sources:\n"
        "  music:\n"
        "    - id: bandcamp-daily\n"
        "      type: rss\n"
        "      url: https://daily.bandcamp.com/feed\n"
        "      kind: release\n"
        "      category: release\n"
        "      tags: [bandcamp, electronic]\n"
        "  shows:\n"
        "    - id: ra-podcast\n"
        "      type: rss\n"
        "      url: https://ra.co/xml/podcast.xml\n"
        "      kind: mix_or_radio\n"
        "      category: podcast\n"
        "      tags: [podcast, mix]\n",
        encoding="utf-8",
    )

    config = load_source_config(path)

    assert config.editorial.watched_artists == ["Skee Mask", "Alessandro Povkh"]
    assert config.editorial.watched_labels == ["Ilian Tape", "Warp"]
    assert config.music_sources[0].category.value == "release"
    assert config.show_sources[0].category.value == "podcast"
```

Add to `tests/test_sources.py`:

```python
def test_parse_rss_candidates_preserves_source_category():
    xml = """<?xml version="1.0"?>
    <rss><channel><item>
      <title>RA.1063 - Deep mix</title>
      <link>https://example.com/mix</link>
      <description>Two hours of house and techno.</description>
    </item></channel></rss>"""
    source = SourceDefinition(
        id="ra-podcast",
        type="rss",
        url="https://example.com/feed.xml",
        kind=CandidateKind.MIX_OR_RADIO,
        category=ContentCategory.PODCAST,
        tags=["podcast", "mix"],
    )

    candidate = parse_rss_candidates(xml, source)[0]

    assert candidate.kind == CandidateKind.MIX_OR_RADIO
    assert candidate.category == ContentCategory.PODCAST
```

- [ ] **Step 2: Run tests to verify failures**

Run:

```bash
python3 -m pytest tests/test_config.py::test_load_source_config_reads_categories_and_watchlist tests/test_sources.py::test_parse_rss_candidates_preserves_source_category -q
```

Expected: FAIL because `ContentCategory`, `show_sources`, watched lists, and candidate category do not exist yet.

- [ ] **Step 3: Implement model additions**

In `telegram_news_bot/models.py`, update `CandidateKind`:

```python
class CandidateKind(str, Enum):
    RELEASE = "release"
    SYNTH_NEWS = "synth_news"
    ARTIST_UPDATE = "artist_update"
    LABEL_NEWS = "label_news"
    MIX_OR_RADIO = "mix_or_radio"
    PODCAST = "podcast"
    SCENE_NEWS = "scene_news"
    GEAR = "gear"
```

Add:

```python
class ContentCategory(str, Enum):
    RELEASE = "release"
    LABEL_NEWS = "label_news"
    MIX_OR_RADIO = "mix_or_radio"
    PODCAST = "podcast"
    SCENE_NEWS = "scene_news"
    GEAR = "gear"
    ARTIST_UPDATE = "artist_update"
```

Add fields:

```python
@dataclass(frozen=True)
class Candidate:
    ...
    category: ContentCategory = ContentCategory.RELEASE
```

```python
@dataclass(frozen=True)
class EditorialConfig:
    ...
    watched_artists: List[str] = field(default_factory=list)
    watched_labels: List[str] = field(default_factory=list)
```

```python
@dataclass(frozen=True)
class SourceDefinition:
    ...
    category: ContentCategory = ContentCategory.RELEASE
```

```python
@dataclass(frozen=True)
class SourceConfig:
    ...
    show_sources: List[SourceDefinition] = field(default_factory=list)
```

- [ ] **Step 4: Implement config loading**

In `telegram_news_bot/config.py`, import `ContentCategory`. Extend `EditorialConfig` creation:

```python
watched_artists=list(editorial_raw.get("watched_artists", [])),
watched_labels=list(editorial_raw.get("watched_labels", [])),
```

Extend `SourceConfig` return:

```python
show_sources=_load_sources(sources_raw.get("shows", []), CandidateKind.MIX_OR_RADIO),
```

In `_load_sources`, parse category:

```python
category_value = item.get("category", kind_value)
category = ContentCategory(category_value)
...
category=category,
```

- [ ] **Step 5: Implement source propagation**

In `telegram_news_bot/sources.py`, pass `category`:

```python
candidate = Candidate(
    source_id=source.id,
    kind=source.kind,
    category=source.category,
    ...
)
```

In `telegram_news_bot/bot.py::from_source_config`, include `source_config.show_sources` in collection:

```python
for source in (
    source_config.music_sources
    + source_config.synth_sources
    + source_config.alessandro_sources
    + source_config.show_sources
):
```

- [ ] **Step 6: Update example config**

Add to `config/sources.example.yml` under `editorial`:

```yaml
  watched_artists:
    - Alessandro Povkh
    - Skee Mask
    - Autechre
    - Actress
    - Rrose
  watched_labels:
    - Warp
    - Planet Mu
    - Hyperdub
    - Ilian Tape
    - PAN
    - AD 93
```

Add `sources.shows`:

```yaml
  shows:
    - id: ra-podcast
      type: rss
      url: https://ra.co/xml/podcast.xml
      kind: mix_or_radio
      category: podcast
      tags: [podcast, mix, house, techno]
```

- [ ] **Step 7: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_models.py tests/test_config.py tests/test_sources.py tests/test_bot.py -q
```

Expected: PASS after changing existing tests to import `ContentCategory` where they construct category-aware candidates and to keep default category `release` where category is irrelevant.

- [ ] **Step 8: Commit**

```bash
git add telegram_news_bot/models.py telegram_news_bot/config.py telegram_news_bot/sources.py telegram_news_bot/bot.py config/sources.example.yml tests/test_models.py tests/test_config.py tests/test_sources.py tests/test_bot.py
git commit -m "feat: add content categories and watchlist config"
```

## Task 3: Expanded RSS Source Set

**Files:**
- Modify: `config/sources.example.yml`
- Modify: `README.md`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write failing config source coverage test**

Add to `tests/test_config.py`:

```python
def test_example_config_contains_autonomous_editorial_sources():
    config = load_source_config(Path("config/sources.example.yml"))
    source_ids = {
        source.id
        for source in (
            config.music_sources
            + config.synth_sources
            + config.alessandro_sources
            + config.show_sources
        )
    }

    assert "bandcamp-daily" in source_ids
    assert "ra-podcast" in source_ids
    assert "xlr8r" in source_ids
    assert "fact" in source_ids
    assert "the-quietus" in source_ids
```

- [ ] **Step 2: Run test to verify failure**

Run:

```bash
python3 -m pytest tests/test_config.py::test_example_config_contains_autonomous_editorial_sources -q
```

Expected: FAIL because the example config still has narrow sources.

- [ ] **Step 3: Update verified RSS sources**

Use only URLs verified as returning RSS:

```yaml
sources:
  music:
    - id: bandcamp-daily
      type: rss
      url: https://daily.bandcamp.com/feed
      kind: release
      category: release
      tags: [bandcamp, electronic, release, label-news]
    - id: xlr8r
      type: rss
      url: https://xlr8r.com/feed/
      kind: scene_news
      category: scene_news
      tags: [xlr8r, electronic, underground, podcast]
    - id: fact
      type: rss
      url: https://www.factmag.com/feed/
      kind: scene_news
      category: scene_news
      tags: [fact, electronic, audiovisual, house, techno]
    - id: the-quietus
      type: rss
      url: https://thequietus.com/feed/
      kind: scene_news
      category: scene_news
      tags: [quietus, independent, electronic, experimental]
  synth:
    - id: synth-news
      type: rss
      url: https://www.synthtopia.com/feed/
      kind: gear
      category: gear
      tags: [synth, sound design, gear]
  shows:
    - id: ra-podcast
      type: rss
      url: https://ra.co/xml/podcast.xml
      kind: mix_or_radio
      category: podcast
      tags: [resident-advisor, podcast, mix, house, techno]
```

Do not add RA news/reviews RSS endpoints in this task: `https://ra.co/xml/news.xml` and `https://ra.co/xml/reviews.xml` returned 404 during verification.

- [ ] **Step 4: Update README source docs**

In `README.md`, add a concise source note:

```markdown
The default config uses verified RSS endpoints for Bandcamp Daily, XLR8R, FACT, The Quietus, Synthtopia, and RA Podcast. RA news/review pages are not configured as RSS because the old XML endpoints currently return 404.
```

- [ ] **Step 5: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_config.py -q
```

Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add config/sources.example.yml README.md tests/test_config.py
git commit -m "feat: expand autonomous editorial sources"
```

## Task 4: Autonomous Scoring And Skip Policy

**Files:**
- Modify: `telegram_news_bot/scoring.py`
- Modify: `telegram_news_bot/scheduler.py`
- Modify: `telegram_news_bot/bot.py`
- Test: `tests/test_scoring.py`
- Test: `tests/test_scheduler.py`
- Test: `tests/test_bot.py`

- [ ] **Step 1: Write failing scoring tests**

Add to `tests/test_scoring.py`:

```python
def test_watched_artist_release_gets_publish_priority():
    candidate = Candidate(
        source_id="bandcamp-daily",
        kind=CandidateKind.RELEASE,
        category=ContentCategory.RELEASE,
        title="Skee Mask - New Pressure",
        artist="Skee Mask",
        tags=["idm", "bass"],
        urls={"source": "https://example.com/release"},
        published_at=datetime.now(timezone.utc),
    )
    editorial = EditorialConfig(
        keywords=["idm", "bass", "broken techno"],
        trusted_sources=["bandcamp-daily"],
        watched_artists=["Skee Mask"],
    )

    score = score_candidate(candidate, editorial)

    assert score.priority == "publish"
    assert "watched-artist:Skee Mask" in score.reasons


def test_generic_edm_blog_item_is_skipped_even_with_link():
    candidate = Candidate(
        source_id="edm-blog",
        kind=CandidateKind.SCENE_NEWS,
        category=ContentCategory.SCENE_NEWS,
        title="Top celebrity DJ drops viral festival anthem",
        tags=["edm", "festival"],
        urls={"source": "https://example.com/edm"},
        summary="A mainstream EDM anthem is going viral with celebrity guests.",
    )
    editorial = EditorialConfig(keywords=["edm"], trusted_sources=[])

    score = score_candidate(candidate, editorial)

    assert score.priority == "skip"
    assert "generic-edm-penalty" in score.reasons
```

- [ ] **Step 2: Write failing bot skip policy test**

Add to `tests/test_bot.py`:

```python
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
    editorial = EditorialConfig(keywords=["idm"])
    runner = BotRunner([candidate], editorial, storage=store, publisher=publisher)

    published, reviews = runner.run_cycle(maximum=1)

    assert published == []
    assert reviews == 0
    assert publisher.published == []
    assert store.has_seen(fingerprint_candidate(candidate))
```

This candidate reaches current `review` level through keyword/link points, but autonomous mode must not publish review items.

- [ ] **Step 3: Run tests to verify failures**

Run:

```bash
python3 -m pytest tests/test_scoring.py tests/test_bot.py::test_run_cycle_skips_review_priority_in_autonomous_mode -q
```

Expected: FAIL because watched boosts do not exist and current scheduling includes review items.

- [ ] **Step 4: Implement watched boosts and penalties**

In `telegram_news_bot/scoring.py`, add helper:

```python
def _matched_option(searchable: str, options: List[str]) -> str:
    for option in options:
        if option.lower() in searchable:
            return option
    return ""
```

Inside `score_candidate`, after trusted label/source checks:

```python
watched_artist = _matched_option(searchable, editorial.watched_artists)
if watched_artist:
    total += 35
    reasons.append("watched-artist:{}".format(watched_artist))

watched_label = _matched_option(searchable, editorial.watched_labels)
if watched_label:
    total += 25
    reasons.append("watched-label:{}".format(watched_label))
```

Add penalty:

```python
if _has_generic_edm_penalty(searchable):
    total -= 45
    reasons.append("generic-edm-penalty")
```

Add helper:

```python
def _has_generic_edm_penalty(searchable: str) -> bool:
    generic_terms = (
        "celebrity dj",
        "festival anthem",
        "viral",
        "mainstage",
        "big room",
        "edm anthem",
        "chart-topping",
    )
    return any(term in searchable for term in generic_terms)
```

- [ ] **Step 5: Implement autonomous publish-only selection**

In `telegram_news_bot/scheduler.py`, change `choose_daily_posts` filter:

```python
if score.priority == "publish"
```

In `telegram_news_bot/bot.py::run_cycle`, ensure non-published candidates are marked seen:

```python
if self.storage:
    for candidate, score in scored:
        fingerprint = fingerprint_candidate(candidate)
        if fingerprint not in chosen_fingerprints:
            self.storage.mark_seen(fingerprint, candidate.primary_url)
```

Do not publish review items from `run_cycle`. Keep `send_review_previews` available as a manual command, but production `run` does not call it.

- [ ] **Step 6: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_scoring.py tests/test_scheduler.py tests/test_bot.py -q
```

Expected: PASS after changing old tests that expected review items to publish automatically so they now expect `review` items to be marked seen and skipped by `run_cycle`.

- [ ] **Step 7: Commit**

```bash
git add telegram_news_bot/scoring.py telegram_news_bot/scheduler.py telegram_news_bot/bot.py tests/test_scoring.py tests/test_scheduler.py tests/test_bot.py
git commit -m "feat: skip uncertain autonomous candidates"
```

## Task 5: AI Gatekeeper And Voice For Insiders

**Files:**
- Modify: `telegram_news_bot/ai_editorial.py`
- Modify: `telegram_news_bot/bot.py`
- Test: `tests/test_ai_editorial.py`
- Test: `tests/test_bot.py`

- [ ] **Step 1: Write failing AI gatekeeper tests**

Add to `tests/test_ai_editorial.py`:

```python
def test_openai_gatekeeper_returns_publish_decision_with_editorial_text():
    client = FakeClient('{"decision":"publish","category":"release","reason":"watched artist and IDM fit","editorial_text":"Нервный релиз без фестивальной позы: сухой broken techno, басовая крошка и много воздуха между ударами."}')
    writer = OpenAIEditorialWriter(client, model="gpt-test")
    candidate = Candidate(
        source_id="bandcamp-daily",
        kind=CandidateKind.RELEASE,
        category=ContentCategory.RELEASE,
        title="Skee Mask - New Pressure",
        artist="Skee Mask",
        tags=["idm", "bass"],
        urls={"source": "https://example.com/release"},
        summary="A new release from Skee Mask.",
    )
    score = Score(total=92, priority="publish", reasons=["watched-artist:Skee Mask"])

    decision = writer.evaluate(candidate, score)

    assert decision.decision == "publish"
    assert decision.category == "release"
    assert "broken techno" in decision.editorial_text
    assert decision.reason == "watched artist and IDM fit"
    call = client.responses.calls[0]
    assert "для людей, которые уже слушают электронную музыку" in call["instructions"].lower()
    assert "верни только json" in call["instructions"].lower()


def test_openai_gatekeeper_returns_skip_decision_without_text():
    client = FakeClient('{"decision":"skip","category":"scene_news","reason":"generic EDM promo","editorial_text":""}')
    writer = OpenAIEditorialWriter(client, model="gpt-test")
    candidate = Candidate(
        source_id="edm-blog",
        kind=CandidateKind.SCENE_NEWS,
        category=ContentCategory.SCENE_NEWS,
        title="Celebrity DJ viral anthem",
        tags=["edm"],
        urls={"source": "https://example.com/edm"},
    )
    score = Score(total=81, priority="publish", reasons=["keyword:edm"])

    decision = writer.evaluate(candidate, score)

    assert decision.decision == "skip"
    assert decision.editorial_text == ""
```

- [ ] **Step 2: Run tests to verify failures**

Run:

```bash
python3 -m pytest tests/test_ai_editorial.py::test_openai_gatekeeper_returns_publish_decision_with_editorial_text tests/test_ai_editorial.py::test_openai_gatekeeper_returns_skip_decision_without_text -q
```

Expected: FAIL because `evaluate` and structured decisions do not exist.

- [ ] **Step 3: Implement gatekeeper decision model**

In `telegram_news_bot/ai_editorial.py`, add:

```python
import json
from dataclasses import dataclass
```

Add:

```python
@dataclass(frozen=True)
class EditorialDecision:
    decision: str
    category: str
    reason: str
    editorial_text: str = ""
```

Replace instructions with gatekeeper-oriented text:

```python
EDITORIAL_INSTRUCTIONS = """
Ты редактор автономного Telegram-канала об электронной музыке.
Пиши для людей, которые уже слушают электронную музыку: IDM, bass, broken techno,
ambient, dub techno, experimental club, leftfield house, Warp, PAN, Ilian Tape,
Hyperdub, NTS и соседние сцены не нужно объяснять с нуля.

Сначала реши, достоин ли материал автопоста.
Публикуй только если он уверенно подходит каналу.
Сомнительное, рекламное, слишком попсовое, устаревшее или тонкое промо верни как skip.

Если decision=publish, напиши по-русски 2-4 плотных предложения:
факт, почему это интересно, одна вкусовая связка.
Не используй хайп, эмодзи, Markdown, HTML, ссылки и рекламный тон.
Не выдумывай даты, цены, участников, лейблы, форматы и технические детали.

Верни только JSON:
{"decision":"publish|skip","category":"release|label_news|mix_or_radio|podcast|scene_news|gear|artist_update","reason":"short reason","editorial_text":"text or empty string"}
""".strip()
```

Add method:

```python
def evaluate(self, candidate: Candidate, score: Score) -> EditorialDecision:
    response = self.client.responses.create(
        model=self.model,
        instructions=EDITORIAL_INSTRUCTIONS,
        input=_candidate_input(candidate, score),
        reasoning={"effort": "low"},
        text={"verbosity": "low"},
        max_output_tokens=MAX_OUTPUT_TOKENS,
    )
    return _parse_decision(getattr(response, "output_text", ""))
```

Keep `write()` as compatibility wrapper:

```python
def write(self, candidate: Candidate, score: Score) -> str:
    decision = self.evaluate(candidate, score)
    if decision.decision != "publish":
        raise AIEditorialError("OpenAI skipped candidate: {}".format(decision.reason))
    return decision.editorial_text
```

Add parser:

```python
def _parse_decision(value: str) -> EditorialDecision:
    text = (value or "").strip()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIEditorialError("OpenAI returned invalid JSON") from exc
    decision = str(raw.get("decision", "")).strip().lower()
    category = str(raw.get("category", "")).strip()
    reason = _clean_plain(str(raw.get("reason", "")))
    editorial_text = str(raw.get("editorial_text", "") or "")
    if decision not in ("publish", "skip"):
        raise AIEditorialError("OpenAI returned invalid decision")
    if decision == "publish":
        editorial_text = _clean_output(editorial_text)
    else:
        editorial_text = ""
    return EditorialDecision(
        decision=decision,
        category=category,
        reason=reason,
        editorial_text=editorial_text,
    )


def _clean_plain(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()
```

- [ ] **Step 4: Integrate gatekeeper in BotRunner**

In `telegram_news_bot/bot.py`, add helper:

```python
def _editorial_decision(self, candidate: Candidate, score: Score) -> Optional[str]:
    if not self.editorial_writer:
        return None
    if hasattr(self.editorial_writer, "evaluate"):
        decision = self.editorial_writer.evaluate(candidate, score)
        if decision.decision != "publish":
            if self.storage:
                self.storage.mark_seen(fingerprint_candidate(candidate), candidate.primary_url)
            return ""
        return decision.editorial_text
    return self.editorial_writer.write(candidate, score)
```

Update `_draft_post` to use this helper. If helper returns `""`, raise a private sentinel exception:

```python
class CandidateSkipped(Exception):
    pass
```

Then:

```python
editorial_text = self._editorial_decision(candidate, score)
if editorial_text == "":
    raise CandidateSkipped()
return draft_post(candidate, score, editorial_text=editorial_text)
```

In `run_cycle`, catch `CandidateSkipped` and do not publish.

Use this pattern in the publish loop:

```python
for item in chosen:
    fingerprint = fingerprint_candidate(item.candidate)
    try:
        draft = self._draft_post(item.candidate, item.score)
    except CandidateSkipped:
        if self.storage:
            self.storage.mark_seen(fingerprint, item.candidate.primary_url)
        continue
    self.publisher.publish(draft)
    if self.storage:
        self.storage.mark_seen(fingerprint, item.candidate.primary_url)
        self.storage.record_published(
            fingerprint,
            item.candidate.primary_url,
            datetime.now(timezone.utc),
        )
    published.append(draft)
```

- [ ] **Step 5: Write bot integration test**

Add to `tests/test_bot.py`:

```python
class SkippingEditorialWriter:
    def evaluate(self, candidate, score):
        from telegram_news_bot.ai_editorial import EditorialDecision
        return EditorialDecision("skip", "scene_news", "too generic", "")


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
    assert store.has_seen(fingerprint_candidate(candidate))
```

- [ ] **Step 6: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_ai_editorial.py tests/test_bot.py -q
```

Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add telegram_news_bot/ai_editorial.py telegram_news_bot/bot.py tests/test_ai_editorial.py tests/test_bot.py
git commit -m "feat: add autonomous ai gatekeeper"
```

## Task 6: Category-Aware Captions

**Files:**
- Modify: `telegram_news_bot/editorial.py`
- Test: `tests/test_editorial.py`

- [ ] **Step 1: Write failing caption tests**

Add to `tests/test_editorial.py`:

```python
def test_podcast_draft_uses_listen_label():
    candidate = Candidate(
        source_id="ra-podcast",
        kind=CandidateKind.MIX_OR_RADIO,
        category=ContentCategory.PODCAST,
        title="RA.1063 - Deep selector",
        tags=["podcast", "mix"],
        urls={"source": "https://example.com/podcast"},
    )
    score = Score(total=91, priority="publish", reasons=["trusted-source:ra-podcast"])

    draft = draft_post(candidate, score, editorial_text="Два часа без прямой фестивальной дуги: много пространства, давления и странных переходов.")

    assert "Слушать:" in draft.caption
    assert "Источник:" not in draft.caption
    assert "Два часа" in draft.caption


def test_scene_news_draft_uses_read_label():
    candidate = Candidate(
        source_id="fact",
        kind=CandidateKind.SCENE_NEWS,
        category=ContentCategory.SCENE_NEWS,
        title="Label announces leftfield compilation",
        tags=["label-news"],
        urls={"source": "https://example.com/news"},
    )
    score = Score(total=91, priority="publish", reasons=["trusted-source:fact"])

    draft = draft_post(candidate, score, editorial_text="Небольшая сцена-сводка, но с хорошим сигналом по лейблу и артистам вокруг него.")

    assert "Читать:" in draft.caption
```

- [ ] **Step 2: Run tests to verify failure**

Run:

```bash
python3 -m pytest tests/test_editorial.py::test_podcast_draft_uses_listen_label tests/test_editorial.py::test_scene_news_draft_uses_read_label -q
```

Expected: FAIL because captions only distinguish release and synth news.

- [ ] **Step 3: Implement category caption routing**

In `telegram_news_bot/editorial.py`, update `draft_post`:

```python
if candidate.category in (ContentCategory.PODCAST, ContentCategory.MIX_OR_RADIO):
    caption = _generic_caption(candidate, editorial_text, link_label="Слушать")
elif candidate.category in (ContentCategory.SCENE_NEWS, ContentCategory.LABEL_NEWS):
    caption = _generic_caption(candidate, editorial_text, link_label="Читать")
elif candidate.category == ContentCategory.GEAR or candidate.kind == CandidateKind.SYNTH_NEWS:
    caption = _synth_caption(candidate, editorial_text=editorial_text)
else:
    caption = _release_caption(candidate, score, editorial_text=editorial_text)
```

Add:

```python
def _generic_caption(candidate: Candidate, editorial_text: Optional[str], link_label: str) -> str:
    paragraph = editorial_text.strip() if editorial_text else candidate.summary or candidate.title
    return "<b>{}</b>\n\n{}\n\n{}: {}".format(
        escape(candidate.title),
        escape(paragraph),
        escape(link_label),
        escape(candidate.primary_url),
    )
```

- [ ] **Step 4: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_editorial.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/editorial.py tests/test_editorial.py
git commit -m "feat: format autonomous content categories"
```

## Task 7: Simple Queue Balance

**Files:**
- Modify: `telegram_news_bot/scheduler.py`
- Test: `tests/test_scheduler.py`

- [ ] **Step 1: Write failing queue balance tests**

Add to `tests/test_scheduler.py`:

```python
def test_choose_daily_posts_prefers_non_gear_when_scores_are_close():
    gear_candidate = Candidate(
        source_id="synth-news",
        kind=CandidateKind.GEAR,
        category=ContentCategory.GEAR,
        title="Plugin update",
        urls={"source": "https://example.com/gear"},
    )
    release_candidate = Candidate(
        source_id="bandcamp-daily",
        kind=CandidateKind.RELEASE,
        category=ContentCategory.RELEASE,
        title="Leftfield release",
        urls={"source": "https://example.com/release"},
    )

    chosen = choose_balanced_daily_posts(
        [
            (gear_candidate, Score(92, "publish", [])),
            (release_candidate, Score(88, "publish", [])),
        ],
        maximum=1,
    )

    assert chosen[0].candidate.title == "Leftfield release"
```

Include these imports at the top of `tests/test_scheduler.py`:

```python
from telegram_news_bot.models import Candidate, CandidateKind, ContentCategory, Score
from telegram_news_bot.scheduler import choose_balanced_daily_posts
```

- [ ] **Step 2: Run test to verify failure**

Run:

```bash
python3 -m pytest tests/test_scheduler.py::test_choose_daily_posts_prefers_non_gear_when_scores_are_close -q
```

Expected: FAIL because balance helper does not exist.

- [ ] **Step 3: Implement balanced choice**

In `telegram_news_bot/scheduler.py`, add:

```python
from telegram_news_bot.models import Candidate, ContentCategory, Score
```

Add:

```python
GEAR_SCORE_PENALTY = 8


def choose_balanced_daily_posts(
    candidates: Iterable[Tuple[Candidate, Score]],
    maximum: int,
) -> List[ScheduledItem]:
    publishable = [
        ScheduledItem(candidate=candidate, score=score)
        for candidate, score in candidates
        if score.priority == "publish"
    ]
    publishable.sort(key=_balanced_sort_key, reverse=True)
    return publishable[:maximum]


def _balanced_sort_key(item: ScheduledItem) -> int:
    penalty = GEAR_SCORE_PENALTY if item.candidate.category == ContentCategory.GEAR else 0
    return item.score.total - penalty
```

Update `BotRunner.run_cycle` to import and call `choose_balanced_daily_posts` instead of `choose_daily_posts`.

- [ ] **Step 4: Run tests to verify pass**

Run:

```bash
python3 -m pytest tests/test_scheduler.py tests/test_bot.py -q
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add telegram_news_bot/scheduler.py telegram_news_bot/bot.py tests/test_scheduler.py tests/test_bot.py
git commit -m "feat: balance autonomous content queue"
```

## Task 8: Production Deployment And Documentation

**Files:**
- Modify: `README.md`
- Modify: `launchd/com.povkh.telegram-news-bot.plist` if interval differs from production target
- Test: full suite

- [ ] **Step 1: Update README**

Add:

```markdown
## Autonomous Channel Mode

The default `run` command is intended to stay alive under launchd. It wakes every 10 minutes, but the scheduler publishes at most one confident candidate every 120 minutes inside the configured Moscow-time window. Uncertain candidates are marked seen and skipped; they are not sent to admin review in normal autonomous mode.

Use `editorial.watched_artists` and `editorial.watched_labels` to shape the channel's taste. Broad RSS sources provide discovery; the watchlist boosts names the channel should care about.
```

- [ ] **Step 2: Run full verification**

Run:

```bash
python3 -m pytest -q
```

Expected: all tests pass.

- [ ] **Step 3: Deploy to production copy**

Copy only tracked project files changed by this feature into `/Users/alessandropovkh/.povkh-telegram-news-bot`, preserving `.env` and the SQLite database:

```bash
rsync -av \
  --exclude '.env' \
  --exclude 'telegram_news_bot.sqlite3' \
  --exclude 'logs/' \
  telegram_news_bot config README.md pyproject.toml setup.cfg setup.py \
  /Users/alessandropovkh/.povkh-telegram-news-bot/
```

- [ ] **Step 4: Restart launchd runner**

Run:

```bash
launchctl kickstart -k gui/$(id -u)/com.povkh.telegram-news-bot
```

- [ ] **Step 5: Verify production runner did not burst-post**

Run:

```bash
tail -n 10 /Users/alessandropovkh/.povkh-telegram-news-bot/logs/launchd-run.log
sqlite3 /Users/alessandropovkh/.povkh-telegram-news-bot/telegram_news_bot.sqlite3 "select count(*), max(published_at) from published_items;"
launchctl print gui/$(id -u)/com.povkh.telegram-news-bot | sed -n '1,55p'
```

Expected:

- launchd state is `running`;
- latest log line is either `published: 0 review_previews: 0` or `published: 1 review_previews: 0`;
- SQLite count does not jump by more than one after restart;
- stderr log remains empty or contains only known transient network failures.

- [ ] **Step 6: Commit docs/deployment config**

```bash
git add README.md launchd/com.povkh.telegram-news-bot.plist
git commit -m "docs: document autonomous channel operations"
```

## Final Verification

Run:

```bash
python3 -m pytest -q
git status --short
```

Expected:

- all tests pass;
- only unrelated pre-existing dirty files remain;
- production runner is active under launchd;
- no burst posting after deployment.
