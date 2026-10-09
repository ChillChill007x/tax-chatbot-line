"""Builds Flex Message JSON payloads. Pure functions — return plain dicts,
line_client.py wraps them into the SDK's FlexMessage type.
"""
import json
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_BASE_PATH = Path(__file__).resolve().parent.parent / "data" / "tax_knowledge_base.json"

BRAND_COLOR = "#1DB446"
BRAND_COLOR_DARK = "#0B7A2E"


@lru_cache(maxsize=1)
def _load_knowledge_base() -> dict:
    with open(KNOWLEDGE_BASE_PATH, encoding="utf-8") as f:
        return json.load(f)


def _baht(amount: float) -> str:
    return f"{round(amount):,}"


def build_tax_result_flex(result: dict) -> dict:
    net_income = _baht(result["net_income"])
    total_tax = _baht(result["total_tax"])
    effective_rate = f"{result['effective_rate_percent']:.2f}"

    bracket_rows = []
    for entry in result["tax_by_bracket"]:
        bracket_rows.append({
            "type": "box",
            "layout": "baseline",
            "contents": [
                {"type": "text", "text": f"ช่วง {entry['range']} ({entry['rate']}%)", "size": "xs", "color": "#888888", "flex": 5, "wrap": True},
                {"type": "text", "text": f"{_baht(entry['tax'])} บาท", "size": "xs", "align": "end", "flex": 3},
            ],
        })

    return {
        "type": "bubble",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": BRAND_COLOR,
            "contents": [
                {"type": "text", "text": "ผลการคำนวณภาษี", "weight": "bold", "size": "lg", "color": "#ffffff"},
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "md",
            "contents": [
                {
                    "type": "box",
                    "layout": "baseline",
                    "contents": [
                        {"type": "text", "text": "เงินได้สุทธิ", "size": "sm", "color": "#888888", "flex": 3},
                        {"type": "text", "text": f"{net_income} บาท", "size": "sm", "align": "end", "flex": 4},
                    ],
                },
                {"type": "separator"},
                {
                    "type": "box",
                    "layout": "vertical",
                    "contents": [
                        {"type": "text", "text": "ภาษีที่ต้องชำระ", "size": "sm", "color": "#888888"},
                        {"type": "text", "text": f"{total_tax} บาท", "size": "xxl", "weight": "bold", "color": BRAND_COLOR_DARK},
                    ],
                },
                {
                    "type": "box",
                    "layout": "baseline",
                    "contents": [
                        {"type": "text", "text": "อัตราภาษีเฉลี่ย", "size": "sm", "color": "#888888", "flex": 3},
                        {"type": "text", "text": f"{effective_rate}%", "size": "sm", "align": "end", "flex": 4},
                    ],
                },
                *([{"type": "separator"}] + bracket_rows if bracket_rows else []),
                {"type": "text", "text": f"ประมาณการปีภาษี {result.get('tax_year', '2568')} • ก่อนหักภาษี ณ ที่จ่าย\nใช้สมมติฐานสิทธิคู่สมรสและบุตรที่ระบุในขั้นตอนคำนวณ", "size": "xs", "color": "#888888", "wrap": True},
            ],
        },
        "footer": {
            "type": "box",
            "layout": "horizontal",
            "spacing": "sm",
            "contents": [
                {"type": "button", "style": "primary", "color": BRAND_COLOR, "action": {"type": "postback", "label": "คำนวณใหม่", "data": "intent=CALCULATE_TAX_START"}},
                {"type": "button", "style": "secondary", "action": {"type": "postback", "label": "ถามคำถามอื่น", "data": "intent=ASK_KNOWLEDGE_PROMPT"}},
            ],
        },
    }


def _build_family_flex() -> dict:
    kb = _load_knowledge_base()
    rows = []
    for item in kb["deductions"]["personal_and_family"]:
        amount = item.get("amount_baht")
        amount_text = f"{amount:,} บาท" if isinstance(amount, (int, float)) else str(amount)
        rows.append({
            "type": "box",
            "layout": "baseline",
            "contents": [
                {"type": "text", "text": item["name"], "size": "sm", "flex": 5, "wrap": True},
                {"type": "text", "text": amount_text, "size": "sm", "align": "end", "flex": 3, "wrap": True},
            ],
        })
        rows.append({"type": "separator"})

    if rows:
        rows.pop()

    return {
        "type": "bubble",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": BRAND_COLOR,
            "contents": [
                {"type": "text", "text": "ค่าลดหย่อนภาษี (ส่วนตัว/ครอบครัว)", "weight": "bold", "size": "md", "color": "#ffffff", "wrap": True},
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": rows,
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "contents": [
                {"type": "text", "text": "ยังมีหมวดประกัน/กองทุน/บริจาคเพิ่มเติม พิมพ์ถามชื่อสิทธิที่สนใจได้เลย", "size": "xs", "color": "#888888", "wrap": True},
            ],
        },
    }


def build_deduction_list_flex() -> dict:
    kb = _load_knowledge_base()
    cards = [_build_family_flex()]
    for category, title in [("insurance_and_investment", "ประกันและการลงทุน"), ("donations", "เงินบริจาค")]:
        items = kb["deductions"][category]
        for offset in range(0, len(items), 6):
            rows = []
            for item in items[offset:offset + 6]:
                amount = item["amount_baht"]
                amount_text = f"{amount:,} บาท" if isinstance(amount, (int, float)) else amount
                rows.extend([
                    {"type": "text", "text": item["name"], "size": "sm", "weight": "bold", "wrap": True},
                    {"type": "text", "text": " • ".join(filter(None, [amount_text, item.get("unit"), item.get("note")])), "size": "xs", "wrap": True, "color": "#536F64"},
                ])
            cards.append({"type": "bubble", "header": {"type": "box", "layout": "vertical", "backgroundColor": BRAND_COLOR_DARK,
                          "contents": [{"type": "text", "text": title, "color": "#FFFFFF", "weight": "bold"}]},
                          "body": {"type": "box", "layout": "vertical", "spacing": "md", "contents": rows},
                          "footer": {"type": "box", "layout": "vertical", "contents": [{"type": "text", "size": "xs", "wrap": True,
                                      "text": "อ้างอิงปีภาษี 2568\n" + (kb["deductions"]["combined_cap_note"] if category == "insurance_and_investment" else "ใช้สิทธิตามเงื่อนไขและหลักฐานของแต่ละรายการ")}]}})
    return {"type": "carousel", "contents": cards}


def build_welcome_flex() -> dict:
    return {
        "type": "bubble",
        "header": {
            "type": "box",
            "layout": "vertical",
            "backgroundColor": BRAND_COLOR,
            "contents": [
                {"type": "text", "text": "สวัสดีค่ะ 👋", "weight": "bold", "size": "lg", "color": "#ffffff"},
                {"type": "text", "text": "ผู้ช่วยภาษีเงินได้บุคคลธรรมดา", "size": "sm", "color": "#ffffff"},
            ],
        },
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "md",
            "contents": [
                {"type": "text", "text": "บอทนี้ช่วยคุณได้ 3 อย่าง:", "wrap": True, "weight": "bold"},
                {"type": "text", "text": "1. ให้ความรู้เรื่องภาษีเงินได้", "wrap": True, "size": "sm"},
                {"type": "text", "text": "2. แนะนำสิทธิค่าลดหย่อนภาษี", "wrap": True, "size": "sm"},
                {"type": "text", "text": "3. คำนวณภาษีเบื้องต้นจากรายได้ของคุณ", "wrap": True, "size": "sm"},
            ],
        },
        "footer": {
            "type": "box",
            "layout": "vertical",
            "spacing": "sm",
            "contents": [
                {"type": "button", "style": "primary", "color": BRAND_COLOR, "action": {"type": "postback", "label": "คำนวณภาษี", "data": "intent=CALCULATE_TAX_START"}},
                {"type": "button", "style": "secondary", "action": {"type": "postback", "label": "ค่าลดหย่อนมีอะไรบ้าง", "data": "intent=ASK_DEDUCTION_LIST"}},
            ],
        },
    }


def build_calculator_entry_flex(url: str) -> dict:
    return {"type": "bubble", "header": {"type": "box", "layout": "vertical", "backgroundColor": BRAND_COLOR_DARK,
            "contents": [{"type": "text", "text": "คำนวณภาษีแบบกรอกฟอร์ม", "color": "#FFFFFF", "weight": "bold", "wrap": True}]},
            "body": {"type": "box", "layout": "vertical", "spacing": "md", "contents": [
                {"type": "text", "text": "กรอกง่าย เห็นภาพรวมในหน้าเดียว", "weight": "bold", "wrap": True},
                {"type": "text", "text": "แตะ ? ข้างช่องที่สงสัย หรือพิมพ์ถามระหว่างกรอกได้ ข้อมูลที่กรอกจะไม่หายเมื่อเปิดคำอธิบาย", "size": "sm", "wrap": True},
                {"type": "text", "text": "สำหรับเงินเดือน • เลือกปีภาษี 2568 / 2569", "size": "xs", "color": "#888888"}]},
            "footer": {"type": "box", "layout": "vertical", "spacing": "sm", "contents": [
                {"type": "button", "style": "primary", "color": BRAND_COLOR_DARK, "action": {"type": "uri", "label": "เปิดฟอร์มคำนวณ", "uri": url}},
                {"type": "button", "style": "link", "action": {"type": "postback", "label": "ใช้แชตแบบเดิม", "data": "intent=CALCULATE_TAX_CHAT"}}]}}


MARITAL_STATUS_QUICK_REPLY = {
    "items": [
        {"type": "action", "action": {"type": "message", "label": "โสด", "text": "โสด"}},
        {"type": "action", "action": {"type": "message", "label": "สมรส", "text": "สมรส"}},
    ]
}

CANCEL_QUICK_REPLY = {
    "items": [
        {"type": "action", "action": {"type": "message", "label": "ยกเลิก", "text": "ยกเลิก"}},
    ]
}
