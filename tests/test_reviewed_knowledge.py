"""Held-out phrasings and boundaries, not copies of the supplied training answers."""
import pytest
from app import ai_answers, ai_client, retrieval
from app.reviewed_knowledge import entries
from scripts.audit_knowledge_import import audit


@pytest.mark.parametrize("question, topic, fragment", [
    ("ภาษี 2568 หมดเขตตอนไหนครับ", "filing-deadline", "8 เมษายน 2569"),
    ("ปีภาษี ๒๕๖๘ ยื่นกระดาษได้ถึงวันไหน", "filing-deadline", "31 มีนาคม"),
    ("มีทั้งเงินเดือนกับรับงานฟรีแลนซ์ต้องใช้แบบอะไร", "filing-forms", "ภ.ง.ด.90"),
    ("เงินเดือนอย่างเดียวจะเลือก ภงด91 ได้ไหม", "filing-forms", "40(1)"),
    ("มีค่าเช่าต้องยื่นครึ่งปีด้วยหรือเปล่า", "half-year", "40(5)"),
    ("ค่าเช่าที่ดินเกษตรหักค่าใช้จ่ายแบบเหมากี่เปอร์เซ็นต์", "rental-expense", "20%"),
    ("เงินเดือนกับค่านายหน้าหักค่าใช้จ่ายได้คนละแสนไหม", "salary-expense", "ไม่ใช่แยกเพดาน"),
    ("อีซี่อีรีซีทต้องมีใบเสร็จแบบไหน", "easy-receipt", "e-Tax Invoice"),
    ("Easy E-Receipt 2.0 ใช้กระดาษแทนอิเล็กทรอนิกส์ได้ไหม", "easy-receipt", "ใช้แทนไม่ได้"),
    ("ขายของออนไลน์ต้องจด VAT ตอนไหน", "vat-registration", "30 วัน"),
    ("ภาษี 3,000 บาทพอดีขอผ่อนได้หรือเปล่า", "installment", "ตั้งแต่ 3,000"),
    ("แบ่งจ่ายภาษีได้กี่งวดครับ", "installment", "3 งวด"),
    ("โสดเงินเดือนรวมทั้งปี 120000 บาทต้องยื่นไหม", "filing-threshold", "ยังไม่เกินเกณฑ์"),
    ("โสดเงินเดือนรวมทั้งปี 120001 บาทต้องยื่นไหม", "filing-threshold", "เกิน 120,000"),
])
def test_reviewed_questions(question, topic, fragment):
    result = retrieval.answer(question)
    assert result["confident"], result
    assert result["topic"] == "reviewed:" + topic
    assert fragment in result["answer"]
    assert result["sources"][0]["url"].startswith("https://www.rd.go.th/")
    assert result["sources"][0]["reviewed_on"] == "2026-10-08"


@pytest.mark.parametrize("question", [
    "Easy E-Receipt ปีภาษี 2569 ลดได้เท่าไหร่",
    "ยื่นภาษีปี 2026 ถึงวันไหน", "Easy E-Receipt ปีนี้", "ยื่นภาษี2569หมดเขตวันไหน",
])
def test_wrong_year_not_answered_from_new_data(question):
    assert retrieval.answer(question)["reason"] == "unsupported_year"


@pytest.mark.parametrize("question", [
    "ซื้อสินค้า Easy E-Receipt 10000 ลดได้หมดไหม",
    "ซื้อ OTOP 50000 ใน Easy E-Receipt ได้สิทธิเท่าไหร่",
    "ซื้อโทรศัพท์ปี 2568 ใช้สิทธิ Easy E-Receipt ได้ไหม",
])
def test_purchase_examples_do_not_certify_eligibility(question):
    result = retrieval.answer(question)
    assert result["reason"] == "clarify"
    assert "วันที่ซื้อ" in result["answer"]


def test_deadline_without_year_and_late_penalty_still_ask():
    assert retrieval.answer("ยื่นภาษีออนไลน์หมดเขตวันไหน")["reason"] == "clarify"
    assert retrieval.answer("ปีภาษี2568ยื่นช้าโดนค่าปรับเท่าไหร่")["reason"] == "clarify"


def test_numbers_are_calculated_not_matched_to_training_example():
    result = retrieval.answer("เงินได้สุทธิ 310000 คำนวณภาษีให้หน่อย")
    assert result["reason"] == "calculated"
    assert "8,500.00" in result["answer"]


def test_import_only_loads_reviewed_material():
    report = audit()
    assert report["records"] == 90
    assert report["questions_used"] > 0
    assert len({d.id for d in retrieval.corpus()}) == len(retrieval.corpus())
    assert all(not d.reference.endswith(".jsonl") for d in retrieval.corpus())
    assert len(entries()) == 16


def test_reviewed_answer_does_not_spend_ai_tokens(monkeypatch):
    monkeypatch.setattr(ai_client, "enabled", lambda: True)
    monkeypatch.setattr(ai_client, "complete", lambda _: pytest.fail("Reviewed response should not call AI"))
    assert ai_answers.answer("ภาษี3000ผ่อนได้ไหม")["reason"] == "reviewed"


def test_four_digit_amount_is_not_a_tax_year():
    assert retrieval.answer("ภาษี2000บาทผ่อนได้ไหม")["reason"] == "reviewed"


@pytest.mark.parametrize("question, topic, fragment", [
    ("โอนเงินจากต่างประเทศต้องเสียภาษีไหม", "foreign-income", "180 วัน"),
    ("ค่าคลอดลูกแฝดลดหย่อนได้สองเท่าไหม", "maternity", "ครรภ์เดียว"),
    ("ค่าฝากครรภ์ข้ามปีเริ่มวงเงินใหม่ไหม", "maternity", "ไม่ได้เริ่มวงเงินใหม่"),
    ("คืนเงินภาษีจะติดตามสถานะได้ที่ไหน", "refund-status", "D-MyTax"),
    ("โดนหัก3%แล้วภาษีจบหรือยัง", "withholding-credit", "ไม่ใช่คำยืนยัน"),
    ("ฟรีแลนซ์รับเขียนเว็บหักค่าใช้จ่าย60%ได้ไหม", "freelance-classification", "ไม่ใช่ทุกกิจการ"),
    ("Thai ESGX มีหลักเกณฑ์อย่างไร", "thai-esgx", "ไม่ใช่ลด 500,000"),
])
def test_source_backed_new_topics(question, topic, fragment):
    result = retrieval.answer(question)
    assert result["topic"] == "reviewed:" + topic, result
    assert fragment in result["answer"]
    assert result["sources"]


def test_esgx_purchase_needs_details():
    assert retrieval.answer("ซื้อ ESGX 200000 บาท ลดได้ไหม")["reason"] == "clarify"


def test_source_register_complete():
    import json
    from pathlib import Path
    rows = json.loads((Path(__file__).resolve().parents[1] / "data/knowledge_sources_2568.json").read_text(encoding="utf-8"))
    assert {r["id"] for r in rows} == {f"SRC-{i:02d}" for i in range(1, 31)}
    assert next(r for r in rows if r["id"] == "SRC-02")["access_status"] == "fetch_failed"
    assert all(r["review_status"] in ("reference_only", "selected_claims_reviewed") for r in rows)
