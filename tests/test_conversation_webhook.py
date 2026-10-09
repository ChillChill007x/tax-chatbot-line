import base64
import hashlib
import hmac
import json
import pytest
from fastapi.testclient import TestClient
from linebot.v3 import WebhookParser
from app import main, line_client, db
from app.conversation_state import ConversationStateManager, ConversationState, ConversationStep
from app.tax_calculator import calculate_tax
from scripts.run_test_cases import run_case
from pathlib import Path


@pytest.mark.parametrize("case", json.loads(Path("tests/test_cases_20.json").read_text(encoding="utf-8")))
def test_acceptance(case):
    run_case(case)


@pytest.mark.parametrize("text", ["nan", "inf", "1e999", "-1", "1,2", "abc", "1_000"])
def test_invalid_income_keeps_step(text):
    main._handle_text_message("คำนวณภาษี", "invalid")
    main._handle_text_message("2568", "invalid")
    assert not main._handle_text_message(text, "invalid")[3]
    assert main.state_manager.get("invalid").step == ConversationStep.AWAITING_INCOME
    main.state_manager.reset("invalid")


def test_cancel_and_switch_to_question():
    main._handle_text_message("คำนวณภาษี", "cancel")
    assert main._handle_text_message("ยกเลิก", "cancel")[2] == "CANCEL"
    main._handle_text_message("คำนวณภาษี", "cancel")
    main._handle_postback("intent=ASK_KNOWLEDGE_PROMPT", "cancel")
    assert main.state_manager.get("cancel").step == ConversationStep.IDLE


def test_expired_states_are_purged(monkeypatch):
    import app.conversation_state as module
    monkeypatch.setattr(module.time, "time", lambda: 1000)
    manager = ConversationStateManager()
    manager.set("old", ConversationState(step=ConversationStep.AWAITING_INCOME))
    monkeypatch.setattr(module.time, "time", lambda: 2000)
    assert manager.get("old").step == ConversationStep.IDLE
    assert not manager._states


@pytest.mark.parametrize("income,children,other", [(float("inf"),0,0), (float("nan"),0,0), (100,1.5,0), (100,0,float("inf"))])
def test_invalid_calculator_values(income, children, other):
    with pytest.raises(ValueError):
        calculate_tax(income, "single", children, other)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(line_client, "LINE_CHANNEL_SECRET", "test-secret")
    monkeypatch.setattr(line_client, "_parser", WebhookParser("test-secret"))
    monkeypatch.setattr(line_client, "reply", lambda *args, **kwargs: True)
    with TestClient(main.app) as client:
        yield client


def signed_post(client, payload):
    for event in payload.get("events", []):
        event.setdefault("mode", "active")
        event.setdefault("webhookEventId", "test-event")
        event.setdefault("deliveryContext", {"isRedelivery": False})
        if event["type"] == "follow":
            event.setdefault("follow", {"isUnblocked": False})
        if event["type"] == "message":
            event["message"].setdefault("quoteToken", "quote-token")
    body = json.dumps(payload)
    signature = base64.b64encode(hmac.new(b"test-secret", body.encode(), hashlib.sha256).digest()).decode()
    return client.post("/webhook", content=body, headers={"x-line-signature": signature})


def test_verify_and_invalid_signature(client):
    assert signed_post(client, {"events": []}).status_code == 200
    assert client.post("/webhook", json={"events": []}).status_code == 400
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("event", [
    {"type": "follow"},
    {"type": "message", "message": {"id": "1", "type": "text", "text": "สวัสดี"}},
    {"type": "postback", "postback": {"data": "intent=ABOUT"}},
])
def test_supported_events_and_private_logs(client, event):
    event.update({"timestamp": 1, "source": {"type": "user", "userId": "private-user"}, "replyToken": "test-token"})
    assert signed_post(client, {"events": [event]}).status_code == 200
    with db.get_connection() as conn:
        row = conn.execute("SELECT user_id, success, response_time_ms FROM message_log").fetchone()
    assert row[0] != "private-user"
    assert row[1] == 1 and row[2] >= 0


def test_log_failure_does_not_fail_webhook(client, monkeypatch):
    def fail(*args):
        raise RuntimeError("database unavailable")
    monkeypatch.setattr(main.system_logger, "log_message", fail)
    assert signed_post(client, {"events": [{"type":"follow", "timestamp":1, "source":{"type":"user","userId":"test"}, "replyToken":"token"}]}).status_code == 200
