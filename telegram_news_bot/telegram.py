from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import requests

from telegram_news_bot.models import DraftPost


class RequestsTransport:
    def __init__(self, token: str, timeout: int = 20):
        self.base_url = "https://api.telegram.org/bot{}".format(token)
        self.timeout = timeout

    def post(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        try:
            response = requests.post(
                "{}/{}".format(self.base_url, method),
                json=payload,
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise RuntimeError(
                "Telegram API {} request failed: {}".format(
                    method,
                    exc.__class__.__name__,
                )
            ) from None
        try:
            data = response.json()
        except ValueError as exc:
            raise RuntimeError(
                "Telegram API returned non-JSON response for {} with HTTP {}".format(
                    method,
                    response.status_code,
                )
            ) from exc
        if response.status_code >= 400:
            description = data.get("description", "HTTP {}".format(response.status_code))
            raise RuntimeError("Telegram API {} failed: {}".format(method, description))
        if not data.get("ok"):
            description = data.get("description", "unknown error")
            raise RuntimeError("Telegram API {} failed: {}".format(method, description))
        return data


class TelegramPublisher:
    def __init__(
        self,
        token: str,
        channel_id: str,
        admin_chat_id: Optional[str] = None,
        transport: Optional[Any] = None,
    ):
        self.channel_id = channel_id
        self.admin_chat_id = admin_chat_id
        self.transport = transport or RequestsTransport(token)

    def publish(self, draft: DraftPost) -> Dict[str, Any]:
        if draft.image_url and not draft.as_text:
            return self.transport.post(
                "sendPhoto",
                {
                    "chat_id": self.channel_id,
                    "photo": draft.image_url,
                    "caption": draft.caption,
                    "parse_mode": "HTML",
                },
            )
        return self.transport.post(
            "sendMessage",
            {
                "chat_id": self.channel_id,
                "text": draft.caption,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
        )

    def send_admin_preview(self, fingerprint: str, draft: DraftPost, score_total: int) -> Dict[str, Any]:
        if not self.admin_chat_id:
            raise ValueError("admin_chat_id is required for previews")
        text = "Preview score: {}\nSource: {}\n\n{}".format(
            score_total,
            draft.source_url,
            draft.caption,
        )
        return self.transport.post(
            "sendMessage",
            {
                "chat_id": self.admin_chat_id,
                "text": text,
                "parse_mode": "HTML",
                "reply_markup": {
                    "inline_keyboard": [
                        [
                            {"text": "Approve", "callback_data": "approve:{}".format(fingerprint)},
                            {"text": "Reject", "callback_data": "reject:{}".format(fingerprint)},
                        ]
                    ]
                },
            },
        )

    def get_updates(self, offset: Optional[int] = None, timeout: int = 20) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"timeout": timeout, "allowed_updates": ["callback_query"]}
        if offset is not None:
            payload["offset"] = offset
        return self.transport.post("getUpdates", payload)

    def answer_callback(self, callback_query_id: str, text: str) -> Dict[str, Any]:
        return self.transport.post(
            "answerCallbackQuery",
            {"callback_query_id": callback_query_id, "text": text},
        )


def parse_admin_callback(value: str) -> Tuple[str, str]:
    action, separator, fingerprint = value.partition(":")
    if separator != ":" or action not in {"approve", "reject"} or not fingerprint:
        raise ValueError("invalid admin callback")
    return action, fingerprint
