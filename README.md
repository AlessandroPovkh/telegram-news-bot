# Telegram News Bot

Python bot for a Telegram music-news channel. It collects release and synth-news candidates, scores them for a dark electronic editorial direction, drafts Russian journalistic posts with optional OpenAI rewriting, and publishes eligible items automatically.

## What It Posts

- Music releases with listening links.
- Synth and electronic instrument news with source links.
- Alessandro Povkh releases and updates with priority scoring.

The editorial filter is tuned toward Lorn, Ital Tek, Warp Records, IDM, bass, glitch, cinematic electronic music, sound design, and adjacent scenes.

## Setup

```bash
python3 -m pip install --user '.[dev]'
cp .env.example .env
```

Edit `.env`:

```bash
TELEGRAM_BOT_TOKEN=123:bot-token
TELEGRAM_CHANNEL_ID=@your_channel
TELEGRAM_ADMIN_CHAT_ID=123456789
OPENAI_API_KEY=sk-your-key
OPENAI_MODEL=gpt-5.5
DATABASE_PATH=telegram_news_bot.sqlite3
```

Create the Telegram bot through `@BotFather`, then add it as an admin in the target channel with permission to post messages.

## Configure Sources

Edit `config/sources.example.yml` or copy it to another YAML file. It contains:

- music RSS feeds;
- synth RSS feeds;
- show and podcast RSS feeds;
- editorial keywords;
- trusted labels and sources;
- daily schedule bounds.

Sources are configuration, not code. Add your real Bandcamp, label, artist, publication, manufacturer, and Alessandro Povkh URLs there.

The default config uses verified RSS endpoints for Bandcamp Daily, XLR8R, FACT, The Quietus, Synthtopia, and RA Podcast. RA news/review pages are not configured as RSS because the old XML endpoints currently return 404.

Default schedule:

```yaml
schedule:
  timezone: Europe/Rome
  daily_min: 0
  daily_max: 6
  start_hour: 10
  end_hour: 22
```

With `daily_max: 10`, the bot spreads the day across 10 near-even slots from `start_hour` through `end_hour` in `schedule.timezone`. The runner may check for due slots more often, but it publishes at most one due post per cycle and enforces spacing since the previous publication, so a restart does not dump missed slots at once.

## Dry Run

Draft sample posts without network or Telegram credentials:

```bash
python3 -m telegram_news_bot dry-run --sources config/sources.example.yml --sample
```

Draft from configured live sources without publishing:

```bash
python3 -m telegram_news_bot dry-run --sources config/sources.example.yml
```

## Run

Run one publishing cycle:

```bash
python3 -m telegram_news_bot run --sources config/sources.example.yml --once
```

Run continuously, checking for due slots every 10 minutes:

```bash
python3 -m telegram_news_bot run --sources config/sources.example.yml --interval-minutes 10
```

High- and medium-confidence posts are published to the channel automatically.

## Free GitHub Actions Hosting

The repository includes `.github/workflows/publish.yml` for a no-server scheduled deployment. It runs one publishing cycle at minute 17 every two hours from 10:00 through 22:00 in `Europe/Rome`:

```yaml
cron: "17 10-22/2 * * *"
timezone: "Europe/Rome"
timeout-minutes: 8
```

That is 7 scheduled runs per day. The hard monthly ceiling is `7 * 31 * 8 = 1736` GitHub Actions minutes, below the GitHub Free private-repository allowance of 2000 minutes per month. Manual `workflow_dispatch` runs use extra minutes, so keep them occasional.

Add these GitHub Actions secrets in the repository settings:

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHANNEL_ID`
- `TELEGRAM_ADMIN_CHAT_ID`
- `OPENAI_API_KEY`

Optionally add an Actions variable:

- `OPENAI_MODEL` (defaults to `gpt-5.5`)

The workflow stores the SQLite database at `data/telegram_news_bot.sqlite3` and persists it with GitHub Actions cache between runs.

## Manual Admin Preview

The normal `run` command publishes eligible posts automatically. To manually inspect medium-confidence items before publishing, send review previews once:

```bash
python3 -m telegram_news_bot send-preview --sources config/sources.example.yml
```

Handle approve/reject button clicks through Telegram polling:

```bash
python3 -m telegram_news_bot poll-admin
```

For a single polling pass:

```bash
python3 -m telegram_news_bot poll-admin --once
```

The callback payloads are `approve:<fingerprint>` and `reject:<fingerprint>`. Approved drafts are published to the channel and recorded as published; rejected drafts are recorded and removed from the review queue.

## Tests

```bash
python3 -m pytest -v
```

## Notes

- The bot will skip already seen, published, and rejected fingerprints.
- Release posts include listening links when source metadata has them.
- If cover art is present, the bot publishes a Telegram photo with caption.
- If image upload is not available, it falls back to a text message.
