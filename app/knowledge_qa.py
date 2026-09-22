"""Answers ASK_KNOWLEDGE questions by fuzzy-matching against the knowledge base.

Never invents numbers: if nothing matches confidently, returns the "unsure"
answer instead of guessing (REQUIREMENTS.md 6.7).
"""
import json
from functools import lru_cache
from pathlib import Path
from typing import Optional

from rapidfuzz import fuzz, process

KNOWLEDGE_BASE_PATH = Path(__file__).resolve().parent.parent / "data" / "tax_knowledge_base.json"

CONFIDENCE_THRESHOLD = 70

UNSURE_ANSWER = (
    "ขออภัยค่ะ/ครับ บอทยังไม่แน่ใจคำตอบสำหรับคำถามนี้ 🙏\n"
    "ลองถามใหม่ให้เจาะจงขึ้น หรือกดปุ่มเมนูด้านล่างเพื่อดูหัวข้อที่บอทตอบได้"
)


@lru_cache(maxsize=1)
def _load_knowledge_base() -> dict:
    with open(KNOWLEDGE_BASE_PATH, encoding="utf-8") as f:
        return json.load(f)


def _format_amount(amount) -> str:
    if isinstance(amount, (int, float)):
        return f"{amount:,.0f} บาท"
    return str(amount)


@lru_cache(maxsize=1)
def _build_extra_lookup() -> dict[str, str]:
    """Maps a searchable keyword string -> a ready-made answer, sourced from
    deductions / tax_brackets / expense_deduction_by_income_type."""
    kb = _load_knowledge_base()
    lookup: dict[str, str] = {}

    for category in ("personal_and_family", "insurance_and_investment"):
        for item in kb["deductions"][category]:
            name = item["name"]
            amount_text = _format_amount(item.get("amount_baht"))
            unit = f" {item['unit']}" if item.get("unit") else ""
            condition = f"\nเงื่อนไข: {item['condition']}" if item.get("condition") else ""
            note = f"\nหมายเหตุ: {item['note']}" if item.get("note") else ""
            lookup[name] = f"{name}: ลดหย่อนได้ {amount_text}{unit}{condition}{note}"

    for item in kb["deductions"].get("donations", []):
        name = item["name"]
        lookup[name] = f"{name}: ลดหย่อนได้ {_format_amount(item.get('amount_baht'))}"

    lookup["อัตราภาษีขั้นบันได อัตราภาษีก้าวหน้า"] = _format_tax_brackets(kb)

    for income_type in kb["expense_deduction_by_income_type"]["types"]:
        key = f"เงินได้ {income_type['code']} {income_type['name']}"
        lookup[key] = f"{income_type['code']} {income_type['name']}: หักค่าใช้จ่าย{income_type['deduction']}"

    return lookup


def _format_tax_brackets(kb: dict) -> str:
    lines = ["อัตราภาษีเงินได้บุคคลธรรมดา (คำนวณจากเงินได้สุทธิ แบบขั้นบันไดสะสม):"]
    for bracket in kb["tax_brackets"]["brackets"]:
        lo = bracket["min"]
        hi = bracket["max"]
        rate = bracket["rate_percent"]
        if hi is None:
            lines.append(f"- {lo:,} บาทขึ้นไป: {rate}%")
        else:
            lines.append(f"- {lo:,}-{hi:,} บาท: {rate}%")
    return "\n".join(lines)


def answer_question(text: str) -> tuple[str, bool]:
    """Returns (answer_text, confident). confident=False means the caller
    should treat this as a FALLBACK for logging purposes."""
    kb = _load_knowledge_base()
    faq = kb["faq"]
    text = text.strip().lower()
    if len(text) < 3:
        return UNSURE_ANSWER, False
    for item in faq:
        if text == item["question"].lower():
            return item["answer"], True
    from app.help_topics import resolve_topic, explain
    topic = resolve_topic(text)
    if topic:
        return explain(topic), True
    lookup = _build_extra_lookup()
    aliases = {
        "ประกันสุขภาพบิดามารดา": "เบี้ยประกันสุขภาพบิดามารดา",
        "ประกันชีวิตแบบบำนาญ": "เบี้ยประกันชีวิตแบบบำนาญ",
        "ประกันชีวิต": "เบี้ยประกันชีวิต (ตนเอง)",
        "ประกันสุขภาพ": "เบี้ยประกันสุขภาพ (ตนเอง)",
        "ประกันสังคม": "เงินสมทบประกันสังคม",
        "rmf": "กองทุนรวมเพื่อการเลี้ยงชีพ (RMF)",
        "ssf": "กองทุน SSF (Super Savings Fund)",
        "thai esgx": "กองทุน Thai ESGX",
        "thai esg": "กองทุน Thai ESG",
    }
    for alias in sorted(aliases, key=len, reverse=True):
        if alias in text:
            answer = lookup[aliases[alias]]
            if alias in ("rmf", "ประกันชีวิตแบบบำนาญ"):
                answer += "\n" + kb["deductions"]["combined_cap_note"]
            return answer, True
    exact = [key for key in lookup if text == key.lower() or key.lower() in text]
    if exact:
        return lookup[max(exact, key=len)], True
    questions = [item["question"] for item in faq]

    match = process.extractOne(text, questions, scorer=fuzz.ratio)
    if match is not None and match[1] >= CONFIDENCE_THRESHOLD:
        idx = questions.index(match[0])
        return faq[idx]["answer"], True

    extra_lookup = _build_extra_lookup()
    keys = list(extra_lookup.keys())
    match2 = process.extractOne(text, keys, scorer=fuzz.WRatio)
    if match2 is not None and match2[1] >= CONFIDENCE_THRESHOLD:
        return extra_lookup[match2[0]], True

    return UNSURE_ANSWER, False
