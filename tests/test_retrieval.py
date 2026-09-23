import json
from pathlib import Path
import pytest
from app import main
from app.retrieval import corpus, answer, retrieve
from app.intent_router import detect_intent, Intent, is_cancel_command
from app.conversation_state import state_manager

CASES = json.loads(Path("tests/retrieval_cases.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", CASES)
def test_retrieval_answers_and_abstentions(case):
    result = answer(case["question"], case.get("context"))
    assert result["confident"] is case["confident"], result
    if "contains" in case:
        assert case["contains"] in result["answer"]
    if "reason" in case:
        assert result["reason"] == case["reason"]
    if "source_count" in case:
        assert len(result["sources"]) == case["source_count"]
    if result["confident"]:
        assert result["sources"]
        documents = {d.id: d for d in corpus()}
        for source in result["sources"]:
            assert documents[source["id"]].answer in result["answer"]
            assert source["tax_year"] == "2568"
    else:
        assert not result["sources"]


def test_search_ranks_specific_policy_above_generic_family_topic():
    hits = retrieve("ประกันสุขภาพบิดามารดาลดหย่อนได้เท่าไหร่")
    assert hits[0].chunk.title == "เบี้ยประกันสุขภาพบิดามารดา"


def test_line_remembers_topic_but_not_previous_raw_question():
    user = "retrieval-context"
    state_manager.reset(user)
    main._handle_text_message("ประกันสุขภาพพ่อแม่ลดหย่อนได้เท่าไหร่", user)
    payloads, _, intent, ok = main._handle_text_message("อันนี้คืออะไร", user)
    assert ok and "15,000" in payloads[0] and intent == "ASK_KNOWLEDGE"
    assert state_manager.get(user).last_topic.startswith("deduction:")
    state_manager.reset(user)


@pytest.mark.parametrize("query", ["คำนวณภาษีแบบขั้นบันไดคืออะไร", "ประกันชีวิตกับประกันสุขภาพต่างกันยังไง", "ยกเลิกประกันชีวิตมีผลยังไง"])
def test_knowledge_questions_not_hijacked_by_commands(query):
    assert detect_intent(query) == Intent.ASK_KNOWLEDGE
    assert not is_cancel_command(query)
