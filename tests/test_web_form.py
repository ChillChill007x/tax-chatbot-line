import pytest
from fastapi.testclient import TestClient
from app import main, config, db, help_topics
from app.conversation_state import state_manager, ConversationStep
from app.line_client import _to_message


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "form-test.db"))
    with TestClient(main.app) as client:
        yield client


def test_form_and_assets(client):
    assert 'lang="th"' in client.get("/calculator").text
    assert client.get("/").status_code == 200
    assert client.get("/static/calculator.js").status_code == 200
    config_data = client.get("/api/form-config").json()
    assert "marital" in config_data["topics"]
    assert "LINE_CHANNEL_SECRET" not in str(config_data)


def test_form_reference_case_and_no_financial_log(client):
    response = client.post("/api/calculate", json={"income":480000, "social_security":9000})
    assert response.status_code == 200
    assert response.json()["total_tax"] == 8600
    with db.get_connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM message_log").fetchone()[0] == 0


def test_monthly_plus_bonus_matches_annual(client):
    monthly = client.post("/api/calculate", json={"income":35000,"income_period":"monthly","bonus":60000,"social_security":9000}).json()
    assert monthly["gross_income"] == 480000
    assert monthly["total_tax"] == 8600


def test_marriage_does_not_automatically_grant_spouse_allowance(client):
    base = {"income":600000, "marital_status":"married"}
    without = client.post("/api/calculate", json=base).json()
    with_spouse = client.post("/api/calculate", json={**base,"spouse_eligible":True}).json()
    assert without["total_deductions"] == 60000
    assert with_spouse["total_deductions"] == 120000


def test_basic_children_and_additional_eligibility(client):
    base = {"income":600000, "children_count":2}
    basic = client.post("/api/calculate", json=base).json()
    extra = client.post("/api/calculate", json={**base,"additional_children_count":1}).json()
    assert basic["total_deductions"] == 120000
    assert extra["total_deductions"] == 150000


def test_insurance_caps_explained(client):
    data = client.post("/api/calculate", json={"income":600000,"social_security":12000,"life_insurance":90000,"health_insurance":40000}).json()
    assert data["applied_deductions"] == {"social_security":9000,"life_insurance":90000,"health_insurance":10000,"other":0}
    assert len(data["notes"]) == 2


@pytest.mark.parametrize("fields", [
    {"income":-1}, {"income":"NaN"}, {"income":"Infinity"}, {"income":100,"children_count":1.5},
    {"income":100,"additional_children_count":1}, {"income":100,"spouse_eligible":True},
    {"income":100,"income_period":"weekly"}, {"income":100,"unknown":1},
])
def test_invalid_form_inputs(client, fields):
    assert client.post("/api/calculate", json=fields).status_code == 422


@pytest.mark.parametrize("question,topic", [
    ("โสดและมีคู่สมรสต่างกันยังไง","marital"), ("มีแฟนแต่ไม่ได้จดทะเบียนเลือกอะไร","marital"),
    ("คู่สมรสมีรายได้ต้องเลือกอะไร","marital"), ("กรอกเงินเดือนก่อนหักหรือหลังหัก","income"),
    ("ค่าลดหย่อนคืออะไร","deductions"), ("เงินได้สุทธิหมายถึงอะไร","net"),
    ("บริษัทหักภาษี ณ ที่จ่ายแล้ว","result"), ("ลูกคนที่สองลดหย่อนอย่างไร","children"),
])
def test_natural_questions(client, question, topic):
    result = client.post("/api/ask", json={"question":question}).json()
    assert result["confident"] and result["topic"] == topic
    assert "ตัวอย่าง" in result["answer"]


def test_contextual_follow_up(client):
    result = client.post("/api/ask", json={"question":"อันนี้ใช้ทำอะไร","context":"marital"}).json()
    assert result["topic"] == "marital"
    assert "จดทะเบียน" in result["answer"]
    assert not client.post("/api/ask", json={"question":"อันนี้ใช้ทำอะไร"}).json()["confident"]


def test_unrelated_question_and_oversized_request(client):
    assert not client.post("/api/ask", json={"question":"ซื้อกาแฟที่ไหนดี"}).json()["confident"]
    assert client.post("/api/ask", json={"question":"a"*801}).status_code == 422


def test_web_card_and_legacy_chat(monkeypatch):
    monkeypatch.setattr(config, "PUBLIC_BASE_URL", "https://example.com")
    monkeypatch.setattr(config, "LIFF_ID", "")
    payloads, _, _, _ = main._handle_text_message("คำนวณภาษี", "form-link")
    card = payloads[0]
    assert card["footer"]["contents"][0]["action"]["uri"] == "https://example.com/calculator"
    assert _to_message(card).type == "flex"
    main._handle_postback("intent=CALCULATE_TAX_CHAT", "form-link")
    main._handle_text_message("2568", "form-link")
    main._handle_text_message("480000", "form-link")
    answer = main._handle_text_message("โสดและมีคู่สมรสต่างกันยังไง", "form-link")
    assert answer[2] == "ASK_KNOWLEDGE" and "จดทะเบียน" in answer[0][0]
    assert state_manager.get("form-link").step == ConversationStep.AWAITING_STATUS
    assert state_manager.get("form-link").income == 480000
    main._handle_text_message("โสด", "form-link")
    assert state_manager.get("form-link").step == ConversationStep.AWAITING_CHILDREN
    state_manager.reset("form-link")


def test_liff_url(monkeypatch):
    monkeypatch.setattr(config, "LIFF_ID", "123-demo")
    assert config.calculator_url() == "https://liff.line.me/123-demo"
