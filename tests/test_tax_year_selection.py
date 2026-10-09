import json
import pytest
from fastapi.testclient import TestClient
from app import main, config
from app.conversation_state import state_manager, ConversationStep


def test_year_specific_social_security():
    client = TestClient(main.app)
    totals = []
    for year, cap in [("2568", 9000), ("2569", 10500)]:
        response = client.post('/api/calculate', json={"tax_year": year, "income": 480000, "social_security": 12000})
        assert response.status_code == 200
        data = response.json()
        assert data['tax_year'] == year
        assert data['applied_deductions']['social_security'] == cap
        totals.append(data['total_tax'])
    assert totals == [8600, 8450]


@pytest.mark.parametrize('field', ['other_deductions', 'donation_double', 'donation_general'])
def test_unreviewed_2569_deductions_rejected(field):
    client = TestClient(main.app)
    assert client.post('/api/calculate', json={"tax_year": "2569", "income": 500000, field: 1000}).status_code == 422


def test_unknown_year_and_knowledge_isolation():
    client = TestClient(main.app)
    assert client.post('/api/calculate', json={"tax_year": "2570", "income": 500000}).status_code == 422
    data = client.post('/api/ask', json={"tax_year": "2569", "question": "Easy E-Receipt ลดได้เท่าไร"}).json()
    assert not data['confident'] and not data['sources']
    assert data['tax_year'] == '2569'


@pytest.mark.parametrize('year', ['2568', '2569'])
def test_chat_requires_year_and_keeps_it_in_result(year, monkeypatch):
    monkeypatch.setattr(config, 'PUBLIC_BASE_URL', '')
    monkeypatch.setattr(config, 'LIFF_ID', '')
    user = 'year-test-' + year
    state_manager.reset(user)
    try:
        main._handle_postback('intent=CALCULATE_TAX_CHAT', user)
        assert state_manager.get(user).step == ConversationStep.AWAITING_YEAR
        assert not main._handle_text_message('480000', user)[3]
        assert main._handle_text_message(year, user)[3]
        for text in ['480000', 'โสด', '0', '0']:
            result = main._handle_text_message(text, user)
            assert result[3]
        assert 'ปีภาษี ' + year in json.dumps(result[0], ensure_ascii=False)
    finally:
        state_manager.reset(user)
