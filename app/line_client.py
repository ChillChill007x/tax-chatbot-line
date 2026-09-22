"""Thin wrapper around line-bot-sdk (v3) — isolates the rest of the app from
the SDK's API shape so main.py stays readable.
"""
import logging
import time
from typing import Union

from linebot.v3 import WebhookParser
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    ApiClient,
    Configuration,
    FlexContainer,
    FlexMessage,
    MessagingApi,
    QuickReply,
    ReplyMessageRequest,
    TextMessage,
)

from app.config import LINE_CHANNEL_ACCESS_TOKEN, LINE_CHANNEL_SECRET

logger = logging.getLogger(__name__)

_configuration = Configuration(access_token=LINE_CHANNEL_ACCESS_TOKEN)
_parser = WebhookParser(LINE_CHANNEL_SECRET)

Payload = Union[str, dict]


def parse_webhook_events(body: str, signature: str):
    """Raises InvalidSignatureError if the signature doesn't match — caller
    must reject the request (401/400) in that case."""
    if not LINE_CHANNEL_SECRET or not signature:
        raise InvalidSignatureError("Missing signature configuration")
    return _parser.parse(body, signature)


def _to_message(payload: Payload, quick_reply: dict | None = None):
    if isinstance(payload, dict):
        message = FlexMessage(alt_text="ข้อความจากผู้ช่วยภาษี", contents=FlexContainer.from_dict(payload))
    else:
        message = TextMessage(text=payload)
    if quick_reply is not None:
        message.quick_reply = QuickReply.from_dict(quick_reply)
    return message


def reply(reply_token: str, payloads: list[Payload], quick_reply: dict | None = None, retry: bool = True) -> bool:
    """Sends up to 5 messages (LINE's limit) back to the user. quick_reply,
    if given, is attached to the last message only. Retries once on failure."""
    messages = [_to_message(p) for p in payloads]
    if quick_reply is not None and messages:
        messages[-1].quick_reply = QuickReply.from_dict(quick_reply)

    attempts = 2 if retry else 1
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            with ApiClient(_configuration) as api_client:
                MessagingApi(api_client).reply_message(
                    ReplyMessageRequest(reply_token=reply_token, messages=messages),
                    _request_timeout=(2, 3),
                )
            return True
        except Exception as exc:  # noqa: BLE001 - log and retry/return, never crash the webhook handler
            last_error = exc
            if attempt < attempts - 1:
                time.sleep(0.5)
    logger.error("Failed to reply to LINE after %d attempt(s): %s", attempts, type(last_error).__name__)
    return False
