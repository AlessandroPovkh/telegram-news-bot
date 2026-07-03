from datetime import datetime, timezone

from telegram_news_bot import cli
from telegram_news_bot.models import EditorialConfig, Settings, SourceConfig


class FakeStorage:
    def __init__(self, path):
        self.path = path

    def initialize(self):
        return None

    def count_published_on(self, day, tzinfo=None):
        self.day = day
        self.tzinfo = tzinfo
        return 0

    def latest_published_at(self):
        return datetime(2026, 6, 14, 15, 0, tzinfo=timezone.utc)


def test_cli_has_dry_run_and_run_commands():
    parser = cli.build_parser()

    dry_run = parser.parse_args(["dry-run", "--sources", "config/sources.example.yml"])
    run = parser.parse_args(["run", "--sources", "config/sources.example.yml"])
    poll = parser.parse_args(["poll-admin", "--once"])

    assert dry_run.command == "dry-run"
    assert run.command == "run"
    assert run.interval_minutes == 10
    assert poll.command == "poll-admin"
    assert poll.timeout == 10


def test_poll_admin_does_not_crash_on_expired_callback_answer(monkeypatch):
    class FakePublisher:
        def __init__(self, token, channel_id, admin_chat_id=None):
            self.token = token
            self.channel_id = channel_id
            self.admin_chat_id = admin_chat_id

        def get_updates(self, offset=None, timeout=20):
            return {
                "result": [
                    {
                        "update_id": 1,
                        "callback_query": {
                            "id": "expired-callback",
                            "data": "not-admin-data",
                        },
                    }
                ]
            }

        def answer_callback(self, callback_query_id, text):
            raise RuntimeError(
                "Telegram API answerCallbackQuery failed: Bad Request: query is too old"
            )

    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings("token", "@channel", "123", database_path=":memory:"),
    )
    monkeypatch.setattr(cli, "Storage", FakeStorage)
    monkeypatch.setattr(cli, "TelegramPublisher", FakePublisher)

    assert cli.main(["poll-admin", "--once", "--timeout", "0"]) == 0


def test_runner_from_sources_wires_ai_editor_when_key_is_present(monkeypatch):
    class FakeWriter:
        pass

    writer = FakeWriter()
    calls = []

    monkeypatch.setattr(
        cli,
        "load_source_config",
        lambda path: SourceConfig(editorial=EditorialConfig()),
    )
    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings(
            "token",
            "@channel",
            "123",
            openai_api_key="sk-test",
            database_path=":memory:",
            openai_model="gpt-test",
        ),
    )
    monkeypatch.setattr(cli, "Storage", FakeStorage)
    monkeypatch.setattr(
        cli,
        "create_openai_editor",
        lambda api_key, model: calls.append((api_key, model)) or writer,
        raising=False,
    )

    runner = cli._runner_from_sources("config/sources.example.yml")

    assert calls == [("sk-test", "gpt-test")]
    assert runner.editorial_writer is writer


def test_run_command_calculates_due_posts_in_configured_time_zone(monkeypatch):
    captured = {}

    class FakePublisher:
        def __init__(self, token, channel_id, admin_chat_id=None):
            self.token = token
            self.channel_id = channel_id
            self.admin_chat_id = admin_chat_id

    def fake_due_post_allowance(
        now,
        start_hour,
        end_hour,
        daily_max,
        already_published,
        last_published_at,
        minimum_spacing_minutes,
    ):
        captured["now"] = now
        captured["start_hour"] = start_hour
        captured["end_hour"] = end_hour
        captured["daily_max"] = daily_max
        captured["already_published"] = already_published
        captured["last_published_at"] = last_published_at
        captured["minimum_spacing_minutes"] = minimum_spacing_minutes
        return 0

    monkeypatch.setattr(
        cli,
        "load_source_config",
        lambda path: SourceConfig(
            editorial=EditorialConfig(),
            daily_min=8,
            daily_max=10,
            start_hour=8,
            end_hour=20,
            schedule_timezone="Europe/Rome",
        ),
    )
    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings("token", "@channel", "123", database_path=":memory:"),
    )
    monkeypatch.setattr(cli, "Storage", FakeStorage)
    monkeypatch.setattr(cli, "TelegramPublisher", FakePublisher)
    monkeypatch.setattr(cli, "due_post_allowance", fake_due_post_allowance)

    assert cli.main(["run", "--once", "--interval-minutes", "1"]) == 0

    assert getattr(captured["now"].tzinfo, "key", None) == "Europe/Rome"
    assert captured["start_hour"] == 8
    assert captured["end_hour"] == 20
    assert captured["daily_max"] == 10
    assert captured["last_published_at"] == datetime(2026, 6, 14, 15, 0, tzinfo=timezone.utc)
    assert captured["minimum_spacing_minutes"] == 120


def test_poll_admin_once_returns_failure_when_update_poll_fails(monkeypatch, capsys):
    class FailingPublisher:
        def __init__(self, token, channel_id, admin_chat_id=None):
            self.token = token
            self.channel_id = channel_id
            self.admin_chat_id = admin_chat_id

        def get_updates(self, offset=None, timeout=20):
            raise RuntimeError("read timed out")

    monkeypatch.setattr(
        cli,
        "load_settings",
        lambda: Settings("token", "@channel", "123", database_path=":memory:"),
    )
    monkeypatch.setattr(cli, "Storage", FakeStorage)
    monkeypatch.setattr(cli, "TelegramPublisher", FailingPublisher)

    assert cli.main(["poll-admin", "--once", "--timeout", "0"]) == 1
    assert "Update polling failed: read timed out" in capsys.readouterr().out
