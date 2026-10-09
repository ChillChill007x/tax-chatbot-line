"""Run the acceptance cases through the real conversation handlers, offline."""
import json
from pathlib import Path
from app.main import _handle_text_message
from app.conversation_state import state_manager


def run_case(case):
    user = f"acceptance-{case['id']}"
    state_manager.reset(user)
    try:
        if case["category"] == "knowledge":
            payloads, _, intent, ok = _handle_text_message(case["input"], user)
            assert intent == case["expected_intent"], intent
            assert ok
            assert case["expected_answer_contains"] in json.dumps(payloads, ensure_ascii=False)
        else:
            _handle_text_message("คำนวณภาษี", user)
            _handle_text_message("2568", user)
            for step in case["input_flow"]:
                assert state_manager.get(user).step.value == step["step"]
                payloads, _, _, ok = _handle_text_message(step["reply"], user)
                assert ok
            # Inspect the rendered total, not a second call to the calculator.
            card = payloads[0]
            total = card["body"]["contents"][2]["contents"][1]["text"]
            assert total == f"{round(case['expected_total_tax']):,} บาท", total
    finally:
        state_manager.reset(user)


def main():
    cases = json.loads(Path("tests/test_cases_20.json").read_text(encoding="utf-8"))
    passed = 0
    for case in cases:
        try:
            run_case(case)
            passed += 1
            print(f"PASS {case['id']}")
        except AssertionError as exc:
            print(f"FAIL {case['id']}: {exc}")
    print(f"Accuracy: {passed}/{len(cases)} ({passed / len(cases):.0%})")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
