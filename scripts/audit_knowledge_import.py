"""Validate an intake without executing messages or publishing unchecked answers."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INTAKE = ROOT / "data/imports/2026-10-08"


def audit():
    rows = []
    for number, line in enumerate((INTAKE / "sft_train_messages.jsonl").read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        item = json.loads(line)
        messages = item["messages"]
        if [m["role"] for m in messages] != ["system", "user", "assistant"]:
            raise ValueError(f"Unexpected roles at line {number}")
        if not all(isinstance(m["content"], str) and m["content"].strip() for m in messages):
            raise ValueError(f"Invalid content at line {number}")
        rows.append({"line": number, "question": messages[1]["content"],
                     "tags": item.get("metadata", {}).get("tags", []),
                     "status": "reference_only_not_runtime"})
    reviewed = json.loads((ROOT / "data/reviewed_knowledge_2568.json").read_text(encoding="utf-8-sig"))
    used = {q for entry in reviewed for q in entry["questions"]}
    for row in rows:
        if row["question"] in used:
            row["status"] = "question_used_with_reviewed_answer"
    return {"sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in INTAKE.iterdir() if p.suffix in (".md", ".jsonl")},
            "records": len(rows), "questions_used": sum(r["question"] in used for r in rows),
            "note": "System messages and raw assistant answers are never loaded by the application. Not fine-tuning.",
            "rows": rows}


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
