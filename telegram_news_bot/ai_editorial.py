from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Optional

from telegram_news_bot.models import Candidate, Score


DEFAULT_OPENAI_MODEL = "gpt-5.5"
MAX_OUTPUT_TOKENS = 220
ALLOWED_CATEGORIES = frozenset(
    (
        "release",
        "label_news",
        "mix_or_radio",
        "podcast",
        "scene_news",
        "gear",
        "artist_update",
    )
)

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


class AIEditorialError(RuntimeError):
    pass


@dataclass(frozen=True)
class EditorialDecision:
    decision: str
    category: str
    reason: str
    editorial_text: str = ""


class OpenAIEditorialWriter:
    def __init__(self, client: Any, model: str = DEFAULT_OPENAI_MODEL):
        self.client = client
        self.model = model or DEFAULT_OPENAI_MODEL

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

    def write(self, candidate: Candidate, score: Score) -> str:
        decision = self.evaluate(candidate, score)
        if decision.decision != "publish":
            raise AIEditorialError("OpenAI skipped candidate: {}".format(decision.reason))
        return decision.editorial_text


def create_openai_editor(
    api_key: Optional[str],
    model: str = DEFAULT_OPENAI_MODEL,
) -> Optional[OpenAIEditorialWriter]:
    if not api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None
    return OpenAIEditorialWriter(OpenAI(api_key=api_key), model=model)


def _candidate_input(candidate: Candidate, score: Score) -> str:
    facts = [
        ("Тип", candidate.kind.value),
        ("Источник", candidate.source_id),
        ("Заголовок", candidate.title),
        ("Артист", candidate.artist or ""),
        ("Лейбл", candidate.label or ""),
        ("Теги", ", ".join(candidate.tags)),
        ("Summary", candidate.summary or ""),
        ("Ссылки", _format_urls(candidate)),
        ("Score", str(score.total)),
        ("Приоритет", score.priority),
        ("Причины score", ", ".join(score.reasons)),
    ]
    return "\n".join("{}: {}".format(label, value) for label, value in facts if value)


def _format_urls(candidate: Candidate) -> str:
    return ", ".join("{}={}".format(key, value) for key, value in sorted(candidate.urls.items()))


def _clean_output(value: str) -> str:
    text = re.sub(r"\s+", " ", value or "").strip().strip('"').strip()
    if not text:
        raise AIEditorialError("OpenAI returned empty editorial text")
    if "<" in text or ">" in text:
        raise AIEditorialError("OpenAI returned unsafe markup")
    return text


def _parse_decision(value: str) -> EditorialDecision:
    text = (value or "").strip()
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIEditorialError("OpenAI returned invalid JSON") from exc
    if not isinstance(raw, dict):
        raise AIEditorialError("OpenAI returned invalid JSON object")
    decision = str(raw.get("decision", "")).strip().lower()
    category = str(raw.get("category", "")).strip()
    reason = _clean_plain(str(raw.get("reason", "")))
    editorial_text = str(raw.get("editorial_text", "") or "")
    if decision not in ("publish", "skip"):
        raise AIEditorialError("OpenAI returned invalid decision")
    if category not in ALLOWED_CATEGORIES:
        raise AIEditorialError("OpenAI returned invalid category")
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
