"""Rule-based intent detection: keyword match first, then rapidfuzz fallback.

See REQUIREMENTS.md 6.3. If no keyword matches and the fuzzy score is below
FUZZY_THRESHOLD, we fall through to ASK_KNOWLEDGE (try the knowledge base
before giving up to a hard FALLBACK) — matching the spec's stated priority of
"attempt to find an answer before fully failing".
"""
from enum import Enum

from rapidfuzz import fuzz


class Intent(str, Enum):
    GREETING = "GREETING"
    CALCULATE_TAX_START = "CALCULATE_TAX_START"
    ASK_DEDUCTION_LIST = "ASK_DEDUCTION_LIST"
    ASK_KNOWLEDGE = "ASK_KNOWLEDGE"
    ABOUT = "ABOUT"
    FALLBACK = "FALLBACK"


FUZZY_THRESHOLD = 70

KEYWORDS: dict[Intent, list[str]] = {
    Intent.GREETING: [
        "สวัสดี", "หวัดดี", "หวัดดีครับ", "หวัดดีค่ะ", "ดีจ้า", "ดีครับ", "ดีค่ะ", "hello", "hi",
    ],
    Intent.CALCULATE_TAX_START: [
        "คำนวณภาษี", "คิดภาษี", "อยากรู้ว่าต้องเสียภาษีเท่าไหร่", "เสียภาษีเท่าไหร่",
        "คำนวณเงินได้", "คำนวณภาษีเงินได้", "ช่วยคำนวณภาษี", "อยากคำนวณภาษี",
    ],
    Intent.ASK_DEDUCTION_LIST: [
        "ค่าลดหย่อนมีอะไรบ้าง", "ลดหย่อนอะไรได้บ้าง", "สิทธิลดหย่อนมีอะไรบ้าง", "รายการลดหย่อน",
    ],
    Intent.ABOUT: [
        "เกี่ยวกับเรา", "บอทนี้คืออะไร", "แนะนำตัว", "บอทคืออะไร", "about",
    ],
}

CANCEL_KEYWORDS = ["ยกเลิก", "cancel", "หยุด", "เลิก"]


def is_cancel_command(text: str) -> bool:
    lowered = text.strip().lower()
    return lowered in (*CANCEL_KEYWORDS, "หยุดก่อน", "ยกเลิกการคำนวณ", "ยกเลิกครับ", "ยกเลิกค่ะ")


def detect_intent(text: str) -> Intent:
    normalized = text.strip()
    if not normalized:
        return Intent.FALLBACK

    lowered = normalized.lower()
    if any(word in lowered for word in ("คืออะไร", "ต่างกัน", "หมายถึง", "ทำไม", "อธิบาย", "อันนี้", "ยังไง", "อย่างไร")) and not lowered.startswith("บอท"):
        return Intent.ASK_KNOWLEDGE
    if lowered in ("ภาษี", "ถามคำถามภาษี", "ถามคำถามอื่น", "rmf", "ssf", "thai esg", "thai esgx"):
        return Intent.ASK_KNOWLEDGE
    from app.knowledge_qa import _load_knowledge_base
    if any(lowered == item["question"].lower() for item in _load_knowledge_base()["faq"]):
        return Intent.ASK_KNOWLEDGE

    from app.help_topics import resolve_topic
    if resolve_topic(text) and not any(word in lowered for word in ("คำนวณ", "คิดภาษี", "เสียภาษีเท่าไหร่")):
        return Intent.ASK_KNOWLEDGE

    for intent, keywords in KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in lowered and (kw not in ("hi", "hello") or lowered == kw):
                return intent

    if any(word in lowered for word in ("ลดหย่อน", "ประกัน", "กองทุน", "เงินได้", "ยื่น", "อัตราภาษี", "บริจาค", "40(")):
        return Intent.ASK_KNOWLEDGE
    if len(lowered) < 4:
        return Intent.ASK_KNOWLEDGE

    best_intent: Intent | None = None
    best_score = 0.0
    for intent, keywords in KEYWORDS.items():
        for kw in keywords:
            if len(kw) < 4:
                continue
            score = fuzz.partial_ratio(lowered, kw.lower())
            if score > best_score:
                best_score = score
                best_intent = intent

    if best_intent is not None and best_score >= FUZZY_THRESHOLD:
        return best_intent

    return Intent.ASK_KNOWLEDGE
