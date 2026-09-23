"""Match explicit actions after spelling normalization; retrieve other questions."""
from enum import Enum


class Intent(str, Enum):
    GREETING = "GREETING"
    CALCULATE_TAX_START = "CALCULATE_TAX_START"
    ASK_DEDUCTION_LIST = "ASK_DEDUCTION_LIST"
    ASK_KNOWLEDGE = "ASK_KNOWLEDGE"
    ABOUT = "ABOUT"
    FALLBACK = "FALLBACK"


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
    from app.text_normalization import normalize_text
    import re
    query = normalize_text(text)
    if not query:
        return Intent.FALLBACK
    # Explicit actions only. Question words and amounts must reach the answer engine.
    plain = re.sub(r"(?:ครับ|ค่ะ|คะ|หน่อย|ให้หน่อย|ให้ที|นะ|จ้า)+$", "", query)
    if plain in {normalize_text(k) for k in KEYWORDS[Intent.GREETING]}:
        return Intent.GREETING
    if plain in {"เริ่มต้นใช้งาน", "เมนูหลัก", "ขอเมนู", "มีเมนูอะไรบ้าง", "กลับหน้าแรก"}:
        return Intent.GREETING
    if plain in {"ทำอะไรได้บ้าง", "บอตทำอะไรได้", "บอตทำอะไรได้บ้าง", "บอททำอะไรได้บ้าง", "ช่วยอะไรได้บ้าง", "ใช้งานยังไง", "สอนวิธีใช้งาน", "ช่วยเหลือ", "ขอคำแนะนำการใช้วิธีคำนวณ"}:
        return Intent.ABOUT
    if any(plain == normalize_text(k) for k in KEYWORDS[Intent.ABOUT]):
        return Intent.ABOUT
    if any(w in query for w in ("ปีนี้", "ปีล่าสุด", "ปัจจุบัน")) or re.search(r"\d", query):
        return Intent.ASK_KNOWLEDGE
    if plain in {normalize_text(k) for k in KEYWORDS[Intent.ASK_DEDUCTION_LIST]} | {"หักลดหย่อนอะไรได้บ้าง", "สิทธิลดหย่อน"}:
        return Intent.ASK_DEDUCTION_LIST
    commands = {normalize_text(k) for k in KEYWORDS[Intent.CALCULATE_TAX_START]}
    commands |= {"เช็คภาษี", "จ่ายภาษีเท่าไหร่", "ลองประเมินภาษี", "ช่วยคำนวณภาษีเงินได้บุคคลธรรมดาเบื้องต้น"}
    if plain in commands:
        return Intent.CALCULATE_TAX_START
    return Intent.ASK_KNOWLEDGE
