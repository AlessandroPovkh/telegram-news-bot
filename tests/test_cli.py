from telegram_news_bot.cli import build_parser


def test_cli_has_dry_run_and_run_commands():
    parser = build_parser()

    dry_run = parser.parse_args(["dry-run", "--sources", "config/sources.example.yml"])
    run = parser.parse_args(["run", "--sources", "config/sources.example.yml"])
    poll = parser.parse_args(["poll-admin", "--once"])

    assert dry_run.command == "dry-run"
    assert run.command == "run"
    assert poll.command == "poll-admin"
