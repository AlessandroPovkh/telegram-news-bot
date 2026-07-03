from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional
from zoneinfo import ZoneInfo

from telegram_news_bot.ai_editorial import create_openai_editor
from telegram_news_bot.bot import BotRunner
from telegram_news_bot.config import load_settings, load_source_config
from telegram_news_bot.models import Candidate, CandidateKind, EditorialConfig
from telegram_news_bot.scheduler import due_post_allowance
from telegram_news_bot.storage import Storage
from telegram_news_bot.telegram import TelegramPublisher, parse_admin_callback


MINIMUM_POST_SPACING_MINUTES = 120


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="telegram-news-bot")
    subparsers = parser.add_subparsers(dest="command", required=True)

    dry_run = subparsers.add_parser("dry-run", help="Draft posts without publishing.")
    dry_run.add_argument("--sources", default="config/sources.example.yml")
    dry_run.add_argument("--sample", action="store_true", help="Use built-in sample candidates.")

    collect = subparsers.add_parser("collect", help="Collect and score candidates once.")
    collect.add_argument("--sources", default="config/sources.example.yml")

    run = subparsers.add_parser("run", help="Run publishing cycles.")
    run.add_argument("--sources", default="config/sources.example.yml")
    run.add_argument("--once", action="store_true", help="Run one cycle and exit.")
    run.add_argument("--interval-minutes", type=int, default=10)

    preview = subparsers.add_parser("send-preview", help="Send review previews to admin.")
    preview.add_argument("--sources", default="config/sources.example.yml")
    preview.add_argument("--sample", action="store_true", help="Send a sample preview.")

    poll = subparsers.add_parser("poll-admin", help="Poll Telegram admin approve/reject callbacks.")
    poll.add_argument("--once", action="store_true", help="Poll once and exit.")
    poll.add_argument("--offset", type=int, default=None)
    poll.add_argument("--timeout", type=int, default=10)

    return parser


def main(argv: Optional[Iterable[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)

    if args.command == "dry-run":
        return _dry_run(args)
    if args.command == "collect":
        return _collect(args)
    if args.command == "run":
        return _run(args)
    if args.command == "send-preview":
        return _send_preview(args)
    if args.command == "poll-admin":
        return _poll_admin(args)
    parser.error("unknown command")
    return 2


def _dry_run(args: argparse.Namespace) -> int:
    runner = BotRunner.from_candidates(_sample_candidates()) if args.sample else _runner_from_sources(args.sources)
    drafts = runner.dry_run()
    for index, draft in enumerate(drafts, start=1):
        print("POST {}".format(index))
        print(draft.caption)
        print("source: {}".format(draft.source_url))
        if draft.image_url:
            print("image: {}".format(draft.image_url))
        print()
    print("drafts: {}".format(len(drafts)))
    return 0


def _collect(args: argparse.Namespace) -> int:
    runner = _runner_from_sources(args.sources)
    scored = runner.scored_candidates()
    for candidate, score in scored:
        print("{} [{}] score={} priority={}".format(
            candidate.title,
            candidate.kind.value,
            score.total,
            score.priority,
        ))
    print("candidates: {}".format(len(scored)))
    return 0


def _run(args: argparse.Namespace) -> int:
    while True:
        source_config = load_source_config(Path(args.sources))
        settings = load_settings()
        storage = Storage(settings.database_path)
        storage.initialize()
        publisher = TelegramPublisher(
            settings.telegram_bot_token,
            settings.telegram_channel_id,
            admin_chat_id=settings.telegram_admin_chat_id,
        )
        schedule_timezone = ZoneInfo(source_config.schedule_timezone)
        now = datetime.now(schedule_timezone)
        allowance = due_post_allowance(
            now,
            start_hour=source_config.start_hour,
            end_hour=source_config.end_hour,
            daily_max=source_config.daily_max,
            already_published=storage.count_published_on(now.date(), schedule_timezone),
            last_published_at=storage.latest_published_at(),
            minimum_spacing_minutes=MINIMUM_POST_SPACING_MINUTES,
        )
        if allowance > 0:
            runner = BotRunner.from_source_config(
                source_config,
                storage=storage,
                publisher=publisher,
                editorial_writer=create_openai_editor(
                    settings.openai_api_key,
                    settings.openai_model,
                ),
            )
            published, reviews = runner.run_cycle(maximum=allowance)
        else:
            published, reviews = [], 0
        print("published: {} review_previews: {}".format(len(published), reviews))
        if args.once:
            return 0
        time.sleep(max(args.interval_minutes, 1) * 60)


def _send_preview(args: argparse.Namespace) -> int:
    settings = load_settings()
    publisher = TelegramPublisher(
        settings.telegram_bot_token,
        settings.telegram_channel_id,
        admin_chat_id=settings.telegram_admin_chat_id,
    )
    if args.sample:
        runner = BotRunner.from_candidates(_sample_candidates())
        runner.publisher = publisher
    else:
        runner = _runner_from_sources(args.sources, with_publisher=True)
    count = runner.send_review_previews()
    print("review_previews: {}".format(count))
    return 0


def _poll_admin(args: argparse.Namespace) -> int:
    settings = load_settings()
    storage = Storage(settings.database_path)
    storage.initialize()
    publisher = TelegramPublisher(
        settings.telegram_bot_token,
        settings.telegram_channel_id,
        admin_chat_id=settings.telegram_admin_chat_id,
    )
    runner = BotRunner([], EditorialConfig(), storage=storage, publisher=publisher)
    offset = args.offset
    while True:
        try:
            updates = publisher.get_updates(offset=offset, timeout=args.timeout)
        except Exception as exc:
            print("Update polling failed: {}".format(exc))
            if args.once:
                return 1
            time.sleep(5)
            continue
        for update in updates.get("result", []):
            offset = int(update["update_id"]) + 1
            callback = update.get("callback_query", {})
            data = callback.get("data", "")
            callback_id = callback.get("id")
            try:
                action, fingerprint = parse_admin_callback(data)
                if action == "approve":
                    runner.approve(fingerprint)
                    message = "Approved"
                else:
                    runner.reject(fingerprint)
                    message = "Rejected"
            except Exception as exc:
                message = "Error: {}".format(exc)
            if callback_id:
                try:
                    publisher.answer_callback(callback_id, message)
                except Exception as exc:
                    print("Callback answer failed: {}".format(exc))
            print(message)
        if args.once:
            return 0


def _runner_from_sources(source_path: str, with_publisher: bool = False) -> BotRunner:
    source_config = load_source_config(Path(source_path))
    settings = load_settings()
    storage = Storage(settings.database_path)
    storage.initialize()
    publisher = None
    if with_publisher:
        publisher = TelegramPublisher(
            settings.telegram_bot_token,
            settings.telegram_channel_id,
            admin_chat_id=settings.telegram_admin_chat_id,
        )
    return BotRunner.from_source_config(
        source_config,
        storage=storage,
        publisher=publisher,
        editorial_writer=create_openai_editor(settings.openai_api_key, settings.openai_model),
    )


def _sample_candidates() -> List[Candidate]:
    return [
        Candidate(
            source_id="manual",
            kind=CandidateKind.RELEASE,
            title="Signal Noir - Rift Pressure",
            artist="Signal Noir",
            label="Fictional Warp",
            tags=["idm", "bass", "dark electronic"],
            urls={
                "bandcamp": "https://example.com/bandcamp",
                "spotify": "https://example.com/spotify",
            },
            image_url="https://example.com/cover.jpg",
        ),
        Candidate(
            source_id="manual",
            kind=CandidateKind.SYNTH_NEWS,
            title="Compact granular synth announced",
            tags=["synth", "sound design"],
            urls={"source": "https://example.com/synth"},
            summary="A compact granular instrument for experimental sound design.",
        ),
    ]


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
