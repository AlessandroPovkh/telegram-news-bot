from telegram_news_bot.models import DraftPost
from telegram_news_bot.telegram import TelegramPublisher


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
