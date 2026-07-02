from telegram_news_bot.editorial import draft_post
from telegram_news_bot.models import Candidate, CandidateKind, ContentCategory, Score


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


def test_release_draft_uses_ai_editorial_text_without_owning_links():
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        label="Fictional Warp",
        tags=["idm", "bass"],
        urls={
            "bandcamp": "https://example.com/bandcamp",
            "spotify": "https://example.com/spotify",
        },
    )
    score = Score(total=91, priority="publish", reasons=["keyword:idm"])

    draft = draft_post(
        candidate,
        score,
        editorial_text="AI <b>мнение</b>: фактура важнее & громче промо.",
    )

    assert "AI &lt;b&gt;мнение&lt;/b&gt;: фактура важнее &amp; громче промо." in draft.caption
    assert "плотная электроника" not in draft.caption
    assert "Слушать:" in draft.caption
    assert "Bandcamp" in draft.caption
    assert "Spotify" in draft.caption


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


def test_synth_news_draft_uses_ai_editorial_text_without_owning_source_link():
    candidate = Candidate(
        source_id="gear",
        kind=CandidateKind.SYNTH_NEWS,
        title="Compact granular synth announced",
        urls={"source": "https://example.com/synth"},
        summary="A compact granular instrument for experimental sound design.",
    )
    score = Score(total=72, priority="review", reasons=["keyword:synth"])

    draft = draft_post(
        candidate,
        score,
        editorial_text="Короткая заметка с мнением о пользе для студии.",
    )

    assert "Короткая заметка с мнением о пользе для студии." in draft.caption
    assert "В фокусе" not in draft.caption
    assert "Источник:" in draft.caption
    assert "https://example.com/synth" in draft.caption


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

    draft = draft_post(
        candidate,
        score,
        editorial_text="Два часа без прямой фестивальной дуги: много пространства, давления и странных переходов.",
    )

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

    draft = draft_post(
        candidate,
        score,
        editorial_text="Небольшая сцена-сводка, но с хорошим сигналом по лейблу и артистам вокруг него.",
    )

    assert "Читать:" in draft.caption


def test_label_news_kind_without_category_uses_read_label():
    candidate = Candidate(
        source_id="manual",
        kind=CandidateKind.LABEL_NEWS,
        title="Label announces leftfield compilation",
        tags=["label-news"],
        urls={"source": "https://example.com/news"},
    )
    score = Score(total=91, priority="publish", reasons=["trusted-source:manual"])

    draft = draft_post(candidate, score)

    assert "Читать:" in draft.caption
    assert "выпускает" not in draft.caption


def test_artist_update_kind_without_category_uses_read_label():
    candidate = Candidate(
        source_id="manual",
        kind=CandidateKind.ARTIST_UPDATE,
        title="Artist shares a new studio note",
        artist="Signal Noir",
        tags=["artist-update"],
        urls={"source": "https://example.com/artist"},
    )
    score = Score(total=91, priority="publish", reasons=["trusted-source:manual"])

    draft = draft_post(candidate, score)

    assert "Читать:" in draft.caption
    assert "выпускает" not in draft.caption


def test_synth_news_draft_does_not_copy_english_summary():
    candidate = Candidate(
        source_id="gear",
        kind=CandidateKind.SYNTH_NEWS,
        title="Compact granular synth announced",
        urls={"source": "https://example.com/synth"},
        summary="A compact granular instrument for experimental sound design.",
    )
    score = Score(total=72, priority="review", reasons=["keyword:synth"])

    draft = draft_post(candidate, score)

    assert "A compact granular instrument" not in draft.caption
    assert "В фокусе" in draft.caption


def test_release_sentence_does_not_duplicate_artist_when_title_contains_artist():
    candidate = Candidate(
        source_id="manual",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        tags=["idm"],
        urls={"source": "https://example.com/release"},
    )
    score = Score(total=72, priority="review", reasons=["keyword:idm"])

    draft = draft_post(candidate, score)

    assert "Signal Noir выпускает Rift Pressure" in draft.caption
    assert "Signal Noir выпускает Signal Noir - Rift Pressure" not in draft.caption
