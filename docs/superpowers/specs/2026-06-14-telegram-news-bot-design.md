# Telegram Music News Bot Design

## Goal

Build a Telegram channel bot that publishes 5 to 10 posts per day about:

- new music releases and listening links;
- synthesizer and electronic music gear news;
- Alessandro Povkh releases and updates.

The editorial direction is dark, precise, and journalistic, tuned toward the world around Lorn, Ital Tek, Warp Records, IDM, bass, glitch, cinematic electronic music, experimental club music, and related labels and artists.

## Recommended Approach

Use hybrid autoposting.

The bot should automatically collect candidates, score them, prepare posts, and publish high-confidence items. Low-confidence or incomplete items should be sent to the admin as previews with approve and reject actions.

This gives the channel daily output without letting weak sources, broken links, duplicate releases, or thin content go straight to the public channel.

## Scope

The first complete version includes:

- scheduled daily posting with a target of 5 to 10 posts;
- source collection from configured RSS feeds, web pages, and music metadata APIs where available;
- release/news relevance scoring;
- duplicate detection;
- post drafting in Russian;
- cover image selection when available;
- listening/source links in every publishable music post;
- Telegram channel publishing;
- admin preview flow for uncertain posts;
- persistent storage for seen items, drafted posts, published posts, and rejected items;
- configuration for channel, admin, sources, schedule, and Alessandro Povkh priority links.

The first version does not include a web dashboard. Admin control happens through Telegram.

## Architecture

The app is a Python service with these modules:

- `config`: loads environment variables and source configuration.
- `sources`: fetches candidate items from RSS, metadata APIs, and configured URLs.
- `normalization`: converts raw source records into a common candidate model.
- `scoring`: assigns relevance, freshness, confidence, and priority scores.
- `dedupe`: prevents reposting the same release, artist news, gear story, or URL.
- `editorial`: builds a clean Russian post draft from candidate metadata.
- `media`: resolves cover art or source images.
- `scheduler`: chooses 5 to 10 daily slots and keeps the post queue filled.
- `telegram`: publishes posts and handles admin approve/reject callbacks.
- `storage`: persists candidates, decisions, and published history in SQLite.

These boundaries keep source fetching, editorial text, scheduling, and Telegram transport independently testable.

## Data Flow

1. The scheduler triggers collection runs several times per day.
2. Source adapters fetch raw items from configured feeds and APIs.
3. The normalizer creates structured candidates with title, artist, label, date, tags, URLs, source name, image URL, and summary text when available.
4. The dedupe layer rejects candidates already seen or published.
5. The scoring layer evaluates scene relevance, freshness, source confidence, link quality, and Alessandro Povkh priority.
6. High-confidence candidates become scheduled posts.
7. Medium-confidence candidates become admin previews.
8. Low-confidence candidates are stored but not posted.
9. Telegram publishing sends cover art plus caption when possible, otherwise text with source links.
10. Published item IDs and URLs are stored to prevent duplicates.

## Sources

Music release candidates can come from:

- Bandcamp tag and label feeds configured by URL;
- MusicBrainz metadata lookups;
- Cover Art Archive for artwork;
- manually configured label, artist, and publication RSS feeds;
- optional Spotify, Apple Music, SoundCloud, YouTube, and Bandcamp links when supplied by source metadata or config.

Synth news candidates can come from:

- configured RSS feeds for synth and electronic instrument publications;
- manufacturer news feeds and release pages;
- manual source URLs for trusted gear announcements.

Alessandro Povkh candidates have a dedicated source list in config and get priority scoring. This can include artist profile links, label links, Bandcamp, Spotify, SoundCloud, YouTube, press pages, or release pages.

The implementation should make sources configurable instead of hard-coding a final editorial list.

## Editorial Rules

Posts are written in Russian and should read like concise music journalism:

- clear headline;
- one or two compact paragraphs;
- concrete facts first: artist, release, label, format, date, instrument, or product;
- atmospheric language only after facts are stated;
- no copied article text;
- no hallucinated details;
- no claim without a source field or link;
- include listening links for release posts whenever available;
- include source links for synth news;
- include a cover image when a reliable artwork URL is found.

The tone should be sharp, visual, and restrained: dark electronics, pressure, texture, rhythm, space, and studio detail. It should avoid generic promo language.

## Post Format

Preferred release post:

```text
<b>Artist - Release Title</b>

Short journalistic paragraph in Russian: what was released, why it fits the channel, sonic reference points, label/date if known.

Listen: Bandcamp | Spotify | Apple Music | YouTube
```

Preferred synth news post:

```text
<b>Manufacturer/Product: concise news angle</b>

Short journalistic paragraph in Russian: what changed, why it matters for electronic musicians, source detail.

Source: link
```

If the post has cover art, publish it as a Telegram photo caption. If the caption exceeds Telegram limits or no image is available, publish it as a text message.

## Relevance Scoring

Scoring should combine:

- scene keywords: Lorn, Ital Tek, Warp, IDM, glitch, bass, experimental, ambient, cinematic, dark electronic, broken beat, sound design;
- labels and sources configured as trusted;
- freshness of release or news item;
- availability of listening/source links;
- image availability;
- similarity to already published items;
- priority boost for Alessandro Povkh;
- penalty for generic mainstream pop, unrelated gear, missing URLs, stale content, and duplicate titles.

Candidates above the publish threshold can be queued automatically. Candidates above the review threshold but below the publish threshold go to admin preview.

## Scheduling

The bot should publish 5 to 10 posts per day.

The schedule is configurable, with sensible defaults:

- 5 baseline slots every day;
- up to 5 extra slots when enough high-confidence candidates exist;
- no two automatic posts too close together;
- Alessandro Povkh updates can preempt normal queue items.

The scheduler should persist decisions so restarts do not duplicate or lose queued posts.

## Admin Flow

The admin receives previews for medium-confidence posts:

- cover image if available;
- final caption draft;
- source URL;
- confidence score;
- approve and reject buttons.

Approve publishes to the target channel and records the item as published. Reject records the item as rejected and prevents the same candidate from coming back immediately.

## Configuration

Runtime configuration should come from `.env` and a YAML source file.

Expected environment variables:

- `TELEGRAM_BOT_TOKEN`;
- `TELEGRAM_CHANNEL_ID`;
- `TELEGRAM_ADMIN_CHAT_ID`;
- `OPENAI_API_KEY` if AI drafting is enabled;
- optional API keys for music services if added later.

Source configuration should include:

- music feeds;
- synth feeds;
- trusted labels and publications;
- scene keywords;
- Alessandro Povkh source URLs;
- posting window and daily min/max.

## Error Handling

The bot should:

- continue if one source fails;
- log source errors with source name and URL;
- skip posts with no usable link;
- skip broken image URLs and fall back to text;
- retry transient Telegram failures;
- never publish a malformed empty caption;
- store failed publish attempts for inspection.

## Testing

The implementation should use test-first development for production behavior.

Required test areas:

- source normalization from sample RSS/API records;
- relevance scoring, including Alessandro Povkh priority;
- duplicate detection by URL, title, artist, and release date;
- post formatting and Telegram caption length handling;
- scheduler daily min/max behavior;
- admin approve/reject decisions;
- storage persistence across restarts;
- Telegram client calls through a fake transport.

## Deployment

The service should run locally or on a small server as a long-running Python process.

Initial deployment can use:

- Python virtual environment;
- `.env` for secrets;
- SQLite database file;
- console logging;
- a simple command such as `python -m telegram_news_bot`.

A later deployment can add Docker or a process manager, but that is not required for the first complete version.

## Acceptance Criteria

The goal is complete when the repository contains:

- runnable bot application code;
- documented setup instructions;
- sample source configuration;
- automated tests for the core behavior;
- a way to dry-run candidate collection and draft generation without publishing;
- Telegram publishing and admin preview flow;
- schedule logic that targets 5 to 10 posts per day;
- support for music releases, synth news, and Alessandro Povkh priority posts;
- post output with links, optional cover art, and clear Russian journalistic text.

## Open Decisions

The design assumes hybrid autoposting because it is the safest first version for a public channel.

The exact live source list, Telegram channel ID, admin chat ID, bot token, and any paid API keys are deployment configuration, not code design blockers.
