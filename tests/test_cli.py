from telegram_news_bot import cli
from telegram_news_bot.models import Settings


class FakeStorage:
    def __init__(self, path):
        self.path = path

    def initialize(self):
        return None


def test_cli_has_dry_run_and_run_commands():
    parser = cli.build_parser()

    dry_run = parser.parse_args(["dry-run", "--sources", "config/sources.example.yml"])
    run = parser.parse_args(["run", "--sources", "config/sources.example.yml"])
    poll = parser.parse_args(["poll-admin", "--once"])

    assert dry_run.command == "dry-run"
    assert run.command == "run"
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
