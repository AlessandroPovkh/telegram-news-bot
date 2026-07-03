# AI Editorial Rewrite Design

## Goal

The bot should keep its current news selection behavior, but generate a fresh short Russian editorial note for each selected item through OpenAI. Each note should read like concise music or gear journalism and include a brief, restrained opinion about why the item is interesting for the channel.

## Scope

This change affects only drafting text. Scoring, source collection, deduplication, scheduling, admin preview, approval, rejection, and Telegram publishing behavior stay the same.

## Behavior

For release candidates, the bot should ask OpenAI for one compact Russian paragraph based on the candidate facts: title, artist, label, tags, summary, source id, and kind. The paragraph should state the release fact first, then add one short editorial opinion about its relevance to dark electronic music, texture, rhythm, pressure, sound design, or the channel's taste when supported by the available facts.

For synth-news candidates, the bot should ask OpenAI for one compact Russian paragraph based on the candidate facts: title, summary, tags, source id, and source link. The paragraph should state what is new first, then add one short editorial opinion about why it may matter for electronic musicians, producers, or sound designers.

OpenAI writes only the editorial paragraph. The local code keeps control of the Telegram HTML heading, listening links, source links, caption length clipping, and image/text publishing mode.

## Guardrails

The prompt must tell the model:

- write in Russian;
- stay brief;
- do not copy the source summary verbatim;
- do not invent dates, prices, formats, collaborators, labels, or technical specs;
- avoid hype and promo language;
- avoid Markdown;
- avoid HTML tags;
- use only facts provided in the prompt;
- include opinion as a restrained editorial judgment, not as a claim of private knowledge.

If the OpenAI request fails, times out, returns empty text, or returns unsafe markup, the bot should fall back to the existing local draft style so posting continues.

## Configuration

The bot already has `OPENAI_API_KEY` in settings. The AI editor should use that environment value when available. If the key is missing, the bot uses local fallback text.

A default model should be configured in code so existing commands keep working without new CLI flags. The model value should be easy to change later.

## Testing

Tests should cover:

- AI-generated paragraph is used when the editor returns text;
- final captions still contain the local heading and links;
- fallback text is used when the AI editor raises an error;
- missing OpenAI dependency or key does not break dry runs;
- Telegram caption limits are preserved.
