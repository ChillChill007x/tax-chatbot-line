import pytest

from app.intent_router import Intent, detect_intent, is_cancel_command


@pytest.mark.parametrize("text", ["สวัสดี", "หวัดดีครับ", "hello"])
def test_greeting_intent(text):
    assert detect_intent(text) == Intent.GREETING


@pytest.mark.parametrize("text", ["คำนวณภาษี", "อยากรู้ว่าต้องเสียภาษีเท่าไหร่", "ช่วยคำนวณภาษีให้หน่อย"])
def test_calculate_tax_start_intent(text):
    assert detect_intent(text) == Intent.CALCULATE_TAX_START


@pytest.mark.parametrize("text", ["ค่าลดหย่อนมีอะไรบ้าง", "ลดหย่อนอะไรได้บ้าง", "สิทธิลดหย่อนมีอะไรบ้าง"])
def test_ask_deduction_list_intent(text):
    assert detect_intent(text) == Intent.ASK_DEDUCTION_LIST


@pytest.mark.parametrize("text", ["เกี่ยวกับเรา", "บอทนี้คืออะไร", "แนะนำตัวหน่อย"])
def test_about_intent(text):
    assert detect_intent(text) == Intent.ABOUT


@pytest.mark.parametrize("text", ["ภาษีเงินได้บุคคลธรรมดาคืออะไร", "รายได้เท่าไหร่ถึงต้องเสียภาษี", "ยื่นภาษีได้ที่ไหนบ้าง"])
def test_unmatched_knowledge_questions_fall_back_to_ask_knowledge(text):
    assert detect_intent(text) == Intent.ASK_KNOWLEDGE


def test_empty_text_is_fallback():
    assert detect_intent("") == Intent.FALLBACK
    assert detect_intent("   ") == Intent.FALLBACK


@pytest.mark.parametrize("text", ["ยกเลิก", "cancel", "หยุดก่อน"])
def test_cancel_command_detection(text):
    assert is_cancel_command(text) is True


def test_non_cancel_text_is_not_cancel_command():
    assert is_cancel_command("คำนวณภาษี") is False
