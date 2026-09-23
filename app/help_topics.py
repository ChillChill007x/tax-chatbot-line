"""Reviewed, contextual explanations shared by LINE and the form. No generated facts."""
import json
import re
from functools import lru_cache
from pathlib import Path
from rapidfuzz import fuzz

SOURCE = "https://www.rd.go.th/60054.html"


@lru_cache(maxsize=1)
def topics():
    return json.loads((Path(__file__).resolve().parent.parent / "data" / "tax_help.json").read_text(encoding="utf-8"))


def normalize(text):
    from app.text_normalization import normalize_text
    return normalize_text(text).replace("ต่างกันยังไง", "ต่างกันอย่างไร").replace("คือไร", "คืออะไร")


def resolve_topic(text: str, context: str | None = None) -> str | None:
    query = normalize(text)
    if context in topics() and query in ("อันนี้คืออะไร", "อันนี้ใช้ทำอะไร", "คืออะไร", "หมายถึงอะไร", "อธิบายเพิ่ม", "ขอตัวอย่าง", "ต้องกรอกอะไร", "ไม่เข้าใจ"):
        return context
    matches = []
    for key, topic in topics().items():
        for keyword in topic["keywords"]:
            word = normalize(keyword)
            if word in query:
                matches.append((len(word), key))
    if matches:
        return max(matches)[1]
    # Full-question similarity avoids a tiny common substring hijacking unrelated questions.
    best = (0, None)
    if len(query) >= 8:
        for key, topic in topics().items():
            for question in topic["questions"]:
                score = fuzz.ratio(query, normalize(question))
                if score > best[0]:
                    best = (score, key)
    return best[1] if best[0] >= 82 else None


def explain(topic: str) -> str:
    item = topics()[topic]
    return item["answer"] + "\n\nตัวอย่าง: " + item["example"]
