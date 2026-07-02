# Autonomous Editorial Channel Design

## Goal

Turn the bot into an autonomous Telegram editorial channel for electronic music. It should run without manual starts or daily review work, publish only high-confidence items, and silently skip uncertain material.

The channel should not be a plugin/synth-news feed. It should cover new artist and label releases, underground electronic music news, mixes, radio shows, podcasts, label activity, selected gear/synth stories, and occasional EDM-adjacent items when they fit the taste profile.

## Editorial Position

The channel writes for people who already listen to electronic music. It should avoid explaining basic genre vocabulary and avoid press-release language.

Primary taste profile:

- IDM, leftfield electronics, broken techno, bass, ambient, electroacoustic edges, glitch, dubwise pressure, experimental club music;
- underground house/techno/electro when the material has texture, sound design, scene relevance, or a strong label/artist context;
- selected EDM only when it is musically relevant, technically interesting, or points to a wider scene movement, not because it is broadly popular.

The voice should feel like a short note from someone with taste:

- factual first;
- one compact reason why it matters;
- no hype, no emojis, no generic "must listen";
- no invented facts;
- no copy-pasted English summary;
- Russian text for the Telegram audience;
- two to four tight sentences when AI drafting is available.

Example direction, not a fixed template:

> Это не фестивальная подача, а нервный клубный материал на стыке broken techno и мутной басовой фактуры. Если хочется чего-то между функциональным треком и странной студийной записью, тут есть за что зацепиться.

## Publishing Policy

The runner should check sources regularly but publish at most one item every two hours.

Default schedule:

- timezone: Europe/Moscow;
- window: 10:00 to 22:00;
- minimum spacing: 120 minutes;
- daily maximum: 6 posts;
- stale missed slots are not backfilled after the slot is old.

If there are no strong candidates, the bot posts nothing. It should not lower quality just to fill the schedule.

## Source Strategy

Use RSS plus an artist/label watchlist.

### Editorial RSS Sources

These sources bring scene news, reviews, mixes, podcasts, and context:

- Bandcamp Daily: electronic releases, album of the day, label reports;
- Resident Advisor: music, reviews, podcasts, mixes, scene news;
- XLR8R: news and podcasts;
- FACT: electronic music, audiovisual culture, Patch Notes, house/techno lists;
- The Quietus: independent music criticism and electronic columns;
- selected EDM feeds only as low-priority discovery inputs.

### Artist/Label Watchlist

The watchlist should let the channel follow specific artists and labels for releases and updates. The initial implementation can use RSS-compatible sources and structured config rather than fragile scraping.

Config should support entries like:

- watched artist name;
- watched label name;
- source URL;
- source type, initially RSS or Apple RSS-compatible feed;
- tags that guide scoring, such as `idm`, `bass`, `ambient`, `label-watch`;
- priority boost when the artist or label is part of the channel taste core.

The watchlist is separate from broad editorial feeds so scoring can treat a watched artist release as more relevant than a generic publication item.

## Content Categories

The bot should classify candidates into editorial categories:

- `release`: new EP, album, single, compilation, reissue worth surfacing;
- `label_news`: label announcement, compilation, catalog move, scene-significant update;
- `mix_or_radio`: radio show, DJ mix, live recording, playlist worth recommending;
- `podcast`: interview, longform conversation, RA/XLR8R/NTS-style program;
- `scene_news`: venue, festival, publication, artist movement, scene context;
- `gear`: synth, plugin, hardware, production tool, but only when musically relevant;
- `artist_update`: direct update from a watched artist.

Gear content should be capped so it cannot dominate the channel.

## Scoring And Gatekeeping

The current numeric scorer should remain as the first pass, but the final autonomous decision needs stricter editorial gatekeeping.

First pass:

- trusted source boost;
- watched artist/label boost;
- freshness boost;
- keyword and tag relevance;
- image/link availability;
- penalties for mainstream pop, generic EDM blog language, stale items, missing source links, duplicate titles, and thin promotional posts.

Second pass with AI when available:

- classify category;
- decide `publish` or `skip`;
- produce a short reason for storage/logging;
- write final Russian editorial paragraph only for `publish`;
- reject outputs that contain unsupported facts, hype, markup, or empty text.

Sensible default: only `publish` candidates go to Telegram. `review` is not used for the autonomous channel; uncertain material becomes `skip`.

## Queue Balance

The bot should avoid repeated same-category posting when there are alternatives.

Target mix, treated as soft limits:

- releases and label updates: majority of posts;
- mixes/radio/podcasts: regular presence;
- scene news: occasional;
- gear/synth/plugin news: minority;
- EDM-adjacent material: rare.

This can start with simple per-day category caps and recent-category avoidance. A more complex queue can wait until the channel has enough source volume.

## Data Flow

1. `run` wakes every 10 minutes under launchd.
2. Scheduler checks whether a two-hour slot is due and not stale.
3. Sources are collected from RSS and watchlist entries.
4. Dedupe removes seen, published, rejected, and near-identical candidates.
5. First-pass scoring ranks candidates.
6. AI gatekeeper evaluates top candidates and returns publish/skip plus editorial text.
7. The best publishable candidate that respects category balance is posted.
8. Published, skipped, and AI failures are stored so the bot does not loop on the same item.

## Failure Handling

- Source failures are recorded and do not stop the cycle.
- AI failure should skip AI-dependent publishing for that candidate unless a strong non-AI fallback is safe.
- Telegram failure should record the failure and leave the item unmarked as published.
- Empty queues are normal and should log `published: 0`.
- The launchd service remains the production process and should be restarted after deployment.

## Testing

Tests should cover:

- two-hour scheduler spacing and stale-slot behavior;
- config loading for watchlist sources and category/tags;
- scoring boosts for watched artists and labels;
- penalties for generic EDM/mainstream material;
- autonomous skip of review/uncertain items;
- AI gatekeeper prompt includes voice, category, and no-hallucination rules;
- category balancing prevents gear/plugin dominance;
- end-to-end run publishes at most one confident candidate.

## Rollout

Implement in small stages:

1. Schedule and config defaults: two-hour spacing, 10:00-22:00 window, daily max 6.
2. Expand content model and config for categories plus artist/label watchlist.
3. Add source entries for trusted editorial feeds and initial watchlist.
4. Tighten scoring and autonomous skip policy.
5. Upgrade AI editorial prompt into a gatekeeper/writer.
6. Add queue balancing.
7. Deploy the patched code to `~/.povkh-telegram-news-bot` and restart launchd.
