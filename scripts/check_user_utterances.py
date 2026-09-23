"""Diagnostic report, not an accuracy score: inspect answers as well as routing."""
import json
from collections import Counter
from pathlib import Path
from app.intent_router import detect_intent, Intent, is_cancel_command
from app.retrieval import answer


def main():
    rows = []
    for question in json.loads(Path("tests/user_utterances.json").read_text(encoding="utf-8-sig")):
        if is_cancel_command(question):
            rows.append({"question": question, "intent": "CANCEL"})
            continue
        intent = detect_intent(question)
        result = answer(question) if intent == Intent.ASK_KNOWLEDGE else {}
        rows.append({"question": question, "intent": intent.value, **result})
    Path("reports").mkdir(exist_ok=True)
    Path("reports/user-utterances.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(dict(Counter(r.get("reason", r["intent"]) for r in rows)), ensure_ascii=False))
    for row in rows:
        if row.get("reason") in ("insufficient_evidence", "retrieved"):
            print(row["question"], "=>", row.get("topic"), row.get("answer", "")[:100])


if __name__ == "__main__":
    main()
