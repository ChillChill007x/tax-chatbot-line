import pytest
from app import knowledge_qa, line_client
from app.main import _handle_text_message
from app.flex_templates import build_deduction_list_flex
from app.tax_calculator import calculate_tax


@pytest.mark.parametrize("question, expected", [
    ("ประกันชีวิตลดหย่อนได้เท่าไหร่", "100,000"),
    ("ประกันสุขภาพลดหย่อนได้เท่าไหร่", "25,000"),
    ("ประกันสุขภาพบิดามารดาลดหย่อนได้เท่าไหร่", "15,000"),
    ("RMF", "500,000"),
    ("Thai ESGX", "300,000"),
])
def test_natural_deduction_questions(question, expected):
    payloads, _, intent, ok = _handle_text_message(question, "knowledge")
    assert ok and intent == "ASK_KNOWLEDGE"
    assert expected in payloads[0]


@pytest.mark.parametrize("question", ["", "a", "วันนี้อากาศเป็นอย่างไร", "ซื้อกาแฟที่ไหนดี"])
def test_unrelated_questions_do_not_invent_answer(question):
    assert not knowledge_qa.answer_question(question)[1]


def test_decimal_not_rounded_during_calculation():
    assert calculate_tax(460000.25, "single", 0, 0)["total_tax"] == pytest.approx(7500.025)


def test_deduction_carousel_validates_with_sdk():
    message = line_client._to_message(build_deduction_list_flex())
    assert message.type == "flex"
    assert len(message.contents.contents) == 4


def test_reply_retries_timeout_once(monkeypatch):
    calls = []
    def fake_reply(self, request, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            raise TimeoutError()
    monkeypatch.setattr(line_client.MessagingApi, "reply_message", fake_reply)
    monkeypatch.setattr(line_client.time, "sleep", lambda seconds: None)
    assert line_client.reply("token", ["hello"])
    assert len(calls) == 2
    assert all(call["_request_timeout"] == (2, 3) for call in calls)
