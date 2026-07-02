import builtins

import pytest

from telegram_news_bot.ai_editorial import (
    AIEditorialError,
    OpenAIEditorialWriter,
    create_openai_editor,
)
from telegram_news_bot.models import Candidate, CandidateKind, ContentCategory, Score


class FakeResponse:
    def __init__(self, output_text):
        self.output_text = output_text


class FakeResponses:
    def __init__(self, output_text):
        self.output_text = output_text
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return FakeResponse(self.output_text)


class FakeClient:
    def __init__(self, output_text='{"decision":"publish","category":"release","reason":"strong fit","editorial_text":"  Свежая короткая заметка с мнением.  "}'):
        self.responses = FakeResponses(output_text)


def test_openai_editorial_writer_calls_responses_api_with_guardrails_and_facts():
    client = FakeClient()
    writer = OpenAIEditorialWriter(client, model="gpt-test")
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        artist="Signal Noir",
        label="Fictional Warp",
        tags=["idm", "bass"],
        urls={"source": "https://example.com/release"},
        summary="English source summary that should not be copied.",
    )
    score = Score(total=91, priority="publish", reasons=["keyword:idm"])

    text = writer.write(candidate, score)

    assert text == "Свежая короткая заметка с мнением."
    call = client.responses.calls[0]
    assert call["model"] == "gpt-test"
    assert call["reasoning"] == {"effort": "low"}
    assert call["text"] == {"verbosity": "low"}
    assert call["max_output_tokens"] == 220
    assert "для людей, которые уже слушают электронную музыку" in call["instructions"].lower()
    assert "верни только json" in call["instructions"].lower()
    assert "не выдумывай" in call["instructions"].lower()
    assert "Signal Noir - Rift Pressure" in call["input"]
    assert "Fictional Warp" in call["input"]
    assert "English source summary" in call["input"]
    assert "keyword:idm" in call["input"]


def test_openai_editorial_writer_rejects_empty_output():
    writer = OpenAIEditorialWriter(
        FakeClient('{"decision":"publish","category":"gear","reason":"fit","editorial_text":"   "}'),
        model="gpt-test",
    )
    candidate = Candidate(
        source_id="gear",
        kind=CandidateKind.SYNTH_NEWS,
        title="Compact granular synth announced",
        urls={"source": "https://example.com/synth"},
    )
    score = Score(total=72, priority="review", reasons=["keyword:synth"])

    with pytest.raises(AIEditorialError, match="empty"):
        writer.write(candidate, score)


def test_openai_editorial_writer_rejects_html_markup():
    writer = OpenAIEditorialWriter(
        FakeClient('{"decision":"publish","category":"gear","reason":"fit","editorial_text":"<b>Рекламный текст</b>"}'),
        model="gpt-test",
    )
    candidate = Candidate(
        source_id="gear",
        kind=CandidateKind.SYNTH_NEWS,
        title="Compact granular synth announced",
        urls={"source": "https://example.com/synth"},
    )
    score = Score(total=72, priority="review", reasons=["keyword:synth"])

    with pytest.raises(AIEditorialError, match="markup"):
        writer.write(candidate, score)


def test_create_openai_editor_returns_none_without_key():
    assert create_openai_editor(None, "gpt-test") is None
    assert create_openai_editor("", "gpt-test") is None


def test_create_openai_editor_returns_none_when_sdk_is_missing(monkeypatch):
    real_import = builtins.__import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "openai":
            raise ImportError("missing openai")
        return real_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    assert create_openai_editor("sk-test", "gpt-test") is None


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


@pytest.mark.parametrize("output_text", ["[]", "123"])
def test_openai_gatekeeper_rejects_non_object_json(output_text):
    writer = OpenAIEditorialWriter(FakeClient(output_text), model="gpt-test")
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        urls={"source": "https://example.com/release"},
    )
    score = Score(total=91, priority="publish", reasons=["keyword:idm"])

    with pytest.raises(AIEditorialError, match="invalid JSON object"):
        writer.evaluate(candidate, score)


def test_openai_gatekeeper_rejects_invalid_category():
    writer = OpenAIEditorialWriter(
        FakeClient('{"decision":"publish","category":"sponsored","reason":"fit","editorial_text":"Короткая редакционная заметка без разметки."}'),
        model="gpt-test",
    )
    candidate = Candidate(
        source_id="bandcamp",
        kind=CandidateKind.RELEASE,
        title="Signal Noir - Rift Pressure",
        urls={"source": "https://example.com/release"},
    )
    score = Score(total=91, priority="publish", reasons=["keyword:idm"])

    with pytest.raises(AIEditorialError, match="invalid category"):
        writer.evaluate(candidate, score)
