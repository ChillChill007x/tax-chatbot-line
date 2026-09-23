import pytest
from app.intent_router import detect_intent, Intent
from app.retrieval import answer
from app import main
from app.conversation_state import state_manager


@pytest.mark.parametrize("query", ["คำนวนภาษี", "คํานวณภาษี", "คิดภาษีไห้หน่อย", "ช่วยคำนวณภาษีให้หน่อย"])
def test_typo_commands(query):
    assert detect_intent(query) == Intent.CALCULATE_TAX_START


@pytest.mark.parametrize("query", ["สัวสดี", "สวัสดีครับ", "หวัดดีค่ะ"])
def test_typo_greetings(query):
    assert detect_intent(query) == Intent.GREETING


@pytest.mark.parametrize("query", ["สวัสดิการ", "ทำไมต้องเสียภาษี", "ภาษีคืออะไร", "การคำนวณภาษีคิดจากอะไรบ้าง", "เงินเดือน 20k เสียภาษีไหม", "ช่วยคิดภาษีปีนี้ให้ที", "คำนวณภาษีปี 2569"])
def test_question_never_opens_calculator(query):
    assert detect_intent(query) == Intent.ASK_KNOWLEDGE


@pytest.mark.parametrize("query, expected", [
    ("ภาษีคืออะไร", "รัฐ"), ("ทำไมต้องเสียภาษี", "กฎหมาย"),
    ("การคำนวณภาษีคิดจากอะไรบ้าง", "เงินได้สุทธิ"),
    ("เอกสาร 50 ทวิ คืออะไร ต้องใช้ทำอะไร", "หนังสือรับรอง"),
    ("เงินเดือน 18000 ต้องเสียภาษีไหม", "0.00 บาท"),
    ("เงินเดือน 30k เสียภาษีป่าว", "2,500.00 บาท"),
    ("เงินเดือน 50k โดนภาษีประมาณกี่บาท", "21,500.00 บาท"),
    ("เงินได้สุทธิ 350000 คำนวณภาษีให้หน่อย", "12,500.00 บาท"),
    ("มีเงินได้สุทธิ 300000 บาท ต้องเสียภาษีกี่เปอร์เซ็นต์", "5%"),
    ("ยื่นภาษียังใง", "efiling.rd.go.th"),
])
def test_answer_content(query, expected):
    result = answer(query)
    assert result["confident"]
    assert expected in result["answer"]


@pytest.mark.parametrize("query, reason", [
    ("เงินเดือน 30000 หักประกันสังคมแล้ว ต้องเสียภาษีป่าว", "clarify"),
    ("รายได้ปีละ 2 ล้าน ต้องเสียภาษีเท่าไหร่", "clarify"),
    ("เงินได้สุทธิเกิน 2 ล้านบาท โดนภาษีขั้นไหน", "clarify"),
    ("ซื้อบ้านหลังแรก ลดหย่อนภาษีได้ไหม", "missing_policy"),
    ("เงินเดือน 30000 ปีนี้ เสียภาษีไหม", "unsupported_year"),
    ("ยื่นภาษีเกินกำหนดโดนค่าปรับเท่าไหร่", "clarify"),
    ("ถ้าซื้อประกันเพิ่ม 20000 จะประหยัดภาษีได้กี่บาท", "clarify"),
])
def test_no_silent_assumptions(query, reason):
    result = answer(query)
    assert not result["confident"]
    assert result["reason"] == reason


def test_screenshot_question_through_line():
    state_manager.reset("natural-questions")
    payloads, _, intent, ok = main._handle_text_message("ทำไมต้องเสียภาษี", "natural-questions")
    assert ok and intent == "ASK_KNOWLEDGE"
    assert "กฎหมาย" in payloads[0]


@pytest.mark.parametrize("query", ["เงินเดือน 30000 โบนัส 50000 เสียภาษีไหม", "เงินเดือน 30000 ทำงาน 6 เดือน", "เงินเดือน 30000 ไม่ครบปี"])
def test_complex_amounts_require_details(query):
    assert answer(query)["reason"] == "clarify"


def test_cancel_works_when_idle():
    state_manager.reset("idle-cancel")
    _, _, intent, ok = main._handle_text_message("ยกเลิก", "idle-cancel")
    assert intent == "CANCEL" and ok


def test_form_api_shares_typo_normalization():
    from fastapi.testclient import TestClient
    with TestClient(main.app) as client:
        result = client.post("/api/ask", json={"question": "ยื่นภาษียังใง"})
    assert result.status_code == 200
    assert "efiling.rd.go.th" in result.json()["answer"]

