# AI Editorial Rewrite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add optional OpenAI rewriting so each selected Telegram news item gets a fresh short Russian editorial paragraph with a restrained opinion.

**Architecture:** Keep selection and publishing unchanged. Add a small OpenAI editorial writer module, let `BotRunner` request an AI paragraph per draft, and keep `editorial.py` responsible for Telegram-safe captions and links. If OpenAI is unavailable or fails, use the existing local caption text.

**Tech Stack:** Python 3.9, pytest, OpenAI Python SDK, OpenAI Responses API.

---

## File Structure

- Create `telegram_news_bot/ai_editorial.py`: OpenAI writer, prompt construction, response cleaning, optional SDK factory.
- Modify `telegram_news_bot/editorial.py`: accept an optional AI paragraph and escape it into the existing caption format.
- Modify `telegram_news_bot/bot.py`: call the writer once for each drafted candidate and record failures.
- Modify `telegram_news_bot/config.py` and `telegram_news_bot/models.py`: load `OPENAI_MODEL` with a default.
- Modify `telegram_news_bot/cli.py`: create the AI writer for configured-source commands when `OPENAI_API_KEY` is present.
- Modify `pyproject.toml`: add the OpenAI SDK dependency.
- Modify `tests/test_editorial.py`, `tests/test_bot.py`, `tests/test_config.py`; create `tests/test_ai_editorial.py`.

## Task 1: Caption Injection

**Files:**
- Modify: `telegram_news_bot/editorial.py`
- Modify: `tests/test_editorial.py`

- [ ] **Step 1: Write failing tests**

Add tests proving `draft_post(candidate, score, editorial_text="...")` uses the supplied paragraph, keeps local links, escapes HTML, and still clips captions.

- [ ] **Step 2: Run focused tests**

Run: `python3 -m pytest tests/test_editorial.py -v`
Expected: fail because `draft_post` does not accept `editorial_text`.

- [ ] **Step 3: Implement minimal caption injection**

Add an optional `editorial_text` parameter to `draft_post`, `_release_caption`, and `_synth_caption`. Use the supplied paragraph when present; otherwise keep the current fallback sentence.

- [ ] **Step 4: Verify focused tests**

Run: `python3 -m pytest tests/test_editorial.py -v`
Expected: pass.

## Task 2: OpenAI Editorial Writer

**Files:**
- Create: `telegram_news_bot/ai_editorial.py`
- Create: `tests/test_ai_editorial.py`
- Modify: `pyproject.toml`

- [ ] **Step 1: Write failing tests**

Add tests for prompt facts, Responses API call parameters, cleaned output, empty-output failure, and missing API-key factory behavior.

- [ ] **Step 2: Run focused tests**

Run: `python3 -m pytest tests/test_ai_editorial.py -v`
Expected: fail because `telegram_news_bot.ai_editorial` does not exist.

- [ ] **Step 3: Implement writer**

Implement `OpenAIEditorialWriter.write(candidate, score)`, `AIEditorialError`, `create_openai_editor(api_key, model)`, and prompt construction. Call `client.responses.create(model=model, instructions=..., input=..., reasoning={"effort": "low"}, text={"verbosity": "low"}, max_output_tokens=220)`.

- [ ] **Step 4: Verify focused tests**

Run: `python3 -m pytest tests/test_ai_editorial.py -v`
Expected: pass.

## Task 3: Runner Integration

**Files:**
- Modify: `telegram_news_bot/bot.py`
- Modify: `tests/test_bot.py`

- [ ] **Step 1: Write failing tests**

Add tests proving `BotRunner` calls the editorial writer for each draft, uses the AI paragraph in published and review drafts, and records a fallback failure when the writer raises.

- [ ] **Step 2: Run focused tests**

Run: `python3 -m pytest tests/test_bot.py -v`
Expected: fail because `BotRunner` does not accept or use an editorial writer.

- [ ] **Step 3: Implement runner integration**

Add an optional `editorial_writer` constructor argument. Route every existing `draft_post(...)` call through a private `_draft_post(candidate, score)` helper that asks the writer for text, catches exceptions, records storage failures when available, and calls `draft_post(candidate, score, editorial_text=paragraph)`.

- [ ] **Step 4: Verify focused tests**

Run: `python3 -m pytest tests/test_bot.py -v`
Expected: pass.

## Task 4: CLI And Config

**Files:**
- Modify: `telegram_news_bot/models.py`
- Modify: `telegram_news_bot/config.py`
- Modify: `telegram_news_bot/cli.py`
- Modify: `tests/test_config.py`
- Modify: `tests/test_cli.py`

- [ ] **Step 1: Write failing tests**

Add tests proving `OPENAI_MODEL` loads with a default and configured-source runner creation passes an AI writer when `OPENAI_API_KEY` is present.

- [ ] **Step 2: Run focused tests**

Run: `python3 -m pytest tests/test_config.py tests/test_cli.py -v`
Expected: fail because `Settings` has no `openai_model` and CLI does not create a writer.

- [ ] **Step 3: Implement config and CLI wiring**

Add `openai_model` to `Settings`, load it from `OPENAI_MODEL` with default `gpt-5.5`, import `create_openai_editor` in CLI, and pass the writer into `BotRunner.from_source_config(...)`.

- [ ] **Step 4: Verify focused tests**

Run: `python3 -m pytest tests/test_config.py tests/test_cli.py -v`
Expected: pass.

## Task 5: Full Verification

**Files:**
- All changed files

- [ ] **Step 1: Run full tests**

Run: `python3 -m pytest -v`
Expected: pass.

- [ ] **Step 2: Run sample dry-run**

Run: `python3 -m telegram_news_bot dry-run --sources config/sources.example.yml --sample`
Expected: exits 0 and prints sample drafts without requiring OpenAI.

- [ ] **Step 3: Review diff**

Run: `git diff --stat && git diff --check`
Expected: no whitespace errors and only planned files changed.
