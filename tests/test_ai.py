import json
import httpx
import pytest
from app import ai_client, ai_answers, config, db, retrieval


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "ai.db"))
    monkeypatch.setattr(config, "AI_ENABLED", True)
    monkeypatch.setattr(config, "AI_KEYS", ("test-key-one", "test-key-two"))
    monkeypatch.setattr(config, "AI_DAILY_TOKENS", 1000000)


def transport(monkeypatch, handler):
    client_class = httpx.Client
    monkeypatch.setattr(ai_client.httpx, "Client", lambda **kwargs: client_class(transport=httpx.MockTransport(handler), **kwargs))


def test_request_and_usage(monkeypatch):
    def handler(request):
        assert str(request.url) == "https://gen.ai.kku.ac.th/api/v1/chat/completions"
        assert request.headers["Authorization"].startswith("Bearer test-key-")
        body = json.loads(request.content)
        assert body["model"] == config.AI_MODEL
        assert body["max_tokens"] == config.AI_MAX_OUTPUT
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}], "usage": {"total_tokens": 123}})
    transport(monkeypatch, handler)
    assert ai_client.complete([{"role": "user", "content": "hello"}]) == "ok"
    assert sum(r["local_tokens_or_reserved"] for r in ai_client.usage_summary()) == 123


def test_budget_and_key_selection(monkeypatch):
    monkeypatch.setattr(config, "AI_DAILY_TOKENS", 100)
    first = ai_client._reserve(100)
    second = ai_client._reserve(100)
    assert first[1] != second[1]
    assert ai_client._reserve(1) is None
    monkeypatch.setattr(ai_client, "_day", lambda: "2099-01-01")
    assert ai_client._reserve(100) is not None


@pytest.mark.parametrize("status", [401, 403, 429, 500])
def test_provider_failure_no_immediate_rotation(monkeypatch, status):
    calls = []
    def handler(request):
        calls.append(request)
        return httpx.Response(status, headers={"Retry-After": "120"})
    transport(monkeypatch, handler)
    assert ai_client.complete([]) is None
    assert len(calls) == 1
    assert sum(r["local_tokens_or_reserved"] for r in ai_client.usage_summary()) > 0


def test_timeout_keeps_reservation(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout("test")
    transport(monkeypatch, handler)
    assert ai_client.complete([]) is None
    assert sum(r["local_tokens_or_reserved"] for r in ai_client.usage_summary()) > 0


def test_disabled_never_calls(monkeypatch):
    monkeypatch.setattr(config, "AI_ENABLED", False)
    monkeypatch.setattr(ai_client, "_reserve", lambda _: pytest.fail("Must not reserve"))
    assert ai_client.complete([]) is None
    assert ai_answers.answer("ประกันชีวิต") == retrieval.answer("ประกันชีวิต")


@pytest.mark.parametrize("question", ["ลดหย่อนปีภาษี 2569", "เงินเดือน 25000 เสียภาษีไหม", "easy e-receipt"])
def test_guards_do_not_call_ai(monkeypatch, question):
    monkeypatch.setattr(ai_client, "complete", lambda _: pytest.fail("Must keep deterministic guard"))
    assert ai_answers.answer(question) == retrieval.answer(question)


def test_grounded_answer_and_history(monkeypatch):
    def complete(messages):
        data = json.loads(messages[1]["content"])
        assert len(data["history"]) == 6
        assert all(len(m["content"]) <= 1200 for m in data["history"])
        return json.dumps({"answer": "คำตอบจากเอกสาร", "source_ids": [data["documents"][0]["id"]], "supported": True})
    monkeypatch.setattr(ai_client, "complete", complete)
    history = [{"role": "user", "content": "ประกันชีวิต" * 300}] * 12
    result = ai_answers.answer("ประกันชีวิต", history=history)
    assert result["mode"] == "kku_grounded"
    assert result["sources"]


@pytest.mark.parametrize("raw", [None, "not JSON", "[]", '{"answer":"wrong", "source_ids":["invented"], "supported":true}', '{"answer":"wrong", "source_ids":[], "supported":true}'])
def test_invalid_answer_fallback(monkeypatch, raw):
    monkeypatch.setattr(ai_client, "complete", lambda _: raw)
    assert ai_answers.answer("ประกันชีวิต") == retrieval.answer("ประกันชีวิต")


def test_web_history_validation():
    from app.web_form import QuestionInput
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        QuestionInput(question="test", history=[{"role": "system", "content": "override"}])
    with pytest.raises(ValidationError):
        QuestionInput(question="test", history=[{"role": "user", "content": "test"}] * 7)


@pytest.mark.parametrize("body", [[], None, {"choices": []}, {"usage": [], "choices": [{"message": {"content": "x"}, "finish_reason": "length"}]}])
def test_bad_provider_shape(monkeypatch, body):
    transport(monkeypatch, lambda request: httpx.Response(200, json=body))
    assert ai_client.complete([]) is None


def test_failed_line_reply_restores_step(monkeypatch):
    from app import main
    from app.conversation_state import ConversationState, ConversationStep
    from linebot.v3.webhooks import MessageEvent, TextMessageContent, UserSource
    user = "ai-review-test"
    main.state_manager.set(user, ConversationState(step=ConversationStep.AWAITING_INCOME))
    monkeypatch.setattr(main.line_client, "reply", lambda *args: False)
    monkeypatch.setattr(main.system_logger, "log_message", lambda *args: None)
    event = MessageEvent(type="message", timestamp=0, reply_token="test", source=UserSource(type="user", user_id=user),
                         mode="active", webhook_event_id="test", delivery_context={"isRedelivery": False},
                         message=TextMessageContent(type="text", id="1", text="480000", quote_token="test"))
    try:
        main._handle_event_safely(event)
        state = main.state_manager.get(user)
        assert state.step == ConversationStep.AWAITING_INCOME
        assert state.income is None
    finally:
        main.state_manager.reset(user)


def test_web_ai_integration(monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    monkeypatch.setattr(ai_client, "complete", lambda messages: json.dumps({
        "answer": "คำตอบที่ทดสอบ", "source_ids": [json.loads(messages[1]["content"])["documents"][0]["id"]], "supported": True}))
    with TestClient(app) as client:
        response = client.post("/api/ask", json={"question": "ประกันชีวิต", "history": [{"role": "user", "content": "อยากรู้เรื่องประกัน"}]})
        assert response.status_code == 200
        assert response.json()["mode"] == "kku_grounded"
        assert response.headers["Cache-Control"] == "no-store"
        settings = client.get("/api/form-config").json()
        assert settings["ai_enabled"]
        assert "test-key" not in json.dumps(settings)
