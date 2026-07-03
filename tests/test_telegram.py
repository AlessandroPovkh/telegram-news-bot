import requests

from telegram_news_bot.models import DraftPost
from telegram_news_bot.telegram import RequestsTransport, TelegramPublisher


class FakeTransport:
    def __init__(self):
        self.calls = []

    def post(self, method, payload):
        self.calls.append((method, payload))
        return {"ok": True, "result": {"message_id": 1}}


def test_telegram_publisher_sends_photo_when_image_exists():
    transport = FakeTransport()
    publisher = TelegramPublisher("token", "@channel", transport=transport)
    draft = DraftPost(
        caption="caption",
        image_url="https://example.com/cover.jpg",
        source_url="https://example.com",
    )

    publisher.publish(draft)

    assert transport.calls[0][0] == "sendPhoto"


def test_telegram_publisher_sends_admin_preview_buttons():
    transport = FakeTransport()
    publisher = TelegramPublisher("token", "@channel", admin_chat_id="123", transport=transport)
    draft = DraftPost(caption="caption", source_url="https://example.com")

    publisher.send_admin_preview("fingerprint", draft, score_total=72)

    method, payload = transport.calls[0]
    assert method == "sendMessage"
    assert payload["chat_id"] == "123"
    assert payload["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "approve:fingerprint"
    assert payload["reply_markup"]["inline_keyboard"][0][1]["callback_data"] == "reject:fingerprint"


def test_telegram_publisher_fetches_updates_with_offset():
    transport = FakeTransport()
    publisher = TelegramPublisher("token", "@channel", admin_chat_id="123", transport=transport)

    publisher.get_updates(offset=42)

    assert transport.calls[0][0] == "getUpdates"
    assert transport.calls[0][1]["offset"] == 42


def test_requests_transport_error_does_not_expose_bot_token(monkeypatch):
    class FakeResponse:
        status_code = 400

        def json(self):
            return {"ok": False, "description": "Bad Request: chat not found"}

    def fake_post(url, json, timeout):
        assert "SECRET_TOKEN" in url
        return FakeResponse()

    monkeypatch.setattr("telegram_news_bot.telegram.requests.post", fake_post)
    transport = RequestsTransport("SECRET_TOKEN")

    try:
        transport.post("sendMessage", {"chat_id": "123"})
    except RuntimeError as exc:
        message = str(exc)
    else:
        raise AssertionError("expected RuntimeError")

    assert "SECRET_TOKEN" not in message
    assert "api.telegram.org" not in message
    assert "chat not found" in message


def test_requests_transport_network_error_does_not_expose_bot_token(monkeypatch):
    def fake_post(url, json, timeout):
        assert "SECRET_TOKEN" in url
        raise requests.exceptions.ReadTimeout(
            "HTTPSConnectionPool(host='api.telegram.org', url='/botSECRET_TOKEN/getUpdates')"
        )

    monkeypatch.setattr("telegram_news_bot.telegram.requests.post", fake_post)
    transport = RequestsTransport("SECRET_TOKEN")

    try:
        transport.post("getUpdates", {"timeout": 10})
    except RuntimeError as exc:
        message = str(exc)
    else:
        raise AssertionError("expected RuntimeError")

    assert "SECRET_TOKEN" not in message
    assert "api.telegram.org" not in message
    assert "getUpdates" in message
