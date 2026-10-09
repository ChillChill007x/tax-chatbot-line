"""FastAPI entrypoint + LINE webhook route.

Verified events run in background threadpool tasks so LINE network latency
does not block the ASGI event loop or webhook acknowledgement.
"""
import logging
import math
import re
from copy import deepcopy
from contextlib import asynccontextmanager
from threading import Lock
from datetime import datetime, timezone
from urllib.parse import parse_qs

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.webhooks import FollowEvent, MessageEvent, PostbackEvent, TextMessageContent

from app import config, help_topics, flex_templates, knowledge_qa, line_client, logger as system_logger
from app.web_form import router as form_router, STATIC
from app.config import LOG_LEVEL
from app.conversation_state import ConversationState, ConversationStep, state_manager
from app.db import init_db
from app.intent_router import Intent, detect_intent, is_cancel_command
from app.tax_calculator import calculate_tax
from app.tax_years import YEARS, limited_answer

logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="Tax Chatbot LINE", lifespan=lifespan)
app.include_router(form_router)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
_event_locks = [Lock() for _ in range(64)]


@app.middleware("http")
async def private_form_responses(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

MARITAL_STATUS_MAP = {"โสด": "single", "single": "single", "สมรส": "married", "married": "married"}

ABOUT_TEXT = (
    "แชตบอตนี้เป็นผลงานโครงงานนักศึกษา ช่วยให้ความรู้เรื่องภาษีเงินได้บุคคลธรรมดา "
    "แนะนำสิทธิค่าลดหย่อน และคำนวณภาษีเบื้องต้นจากรายได้ของคุณ\n\n"
    "ข้อมูลที่ให้เป็นความรู้เบื้องต้นเท่านั้น ไม่ใช่คำแนะนำทางกฎหมายหรือบัญชี "
    "กรุณาตรวจสอบกับกรมสรรพากร (rd.go.th) ก่อนตัดสินใจจริง"
)

FALLBACK_TEXT = (
    "ขออภัยค่ะ/ครับ บอทไม่เข้าใจข้อความนี้ 🙏\n"
    "ลองพิมพ์ \"คำนวณภาษี\", \"ค่าลดหย่อนมีอะไรบ้าง\" หรือกดปุ่มเมนูด้านล่างได้เลย"
)

ERROR_TEXT = "ขออภัยค่ะ/ครับ เกิดข้อผิดพลาดชั่วคราว กรุณาลองใหม่อีกครั้ง"

ASK_INCOME_TEXT = "คำนวณเบื้องต้นสำหรับเงินเดือน 40(1) ตามฐานข้อมูลปีภาษี 2568\nรายได้รวมทั้งปีของคุณกี่บาท? (เช่น 360000)"
ASK_STATUS_TEXT = "เลือกสถานะสำหรับการประมาณ: โสด หรือ สมรส\nสูตรสมรสสมมติว่ามีสิทธิลดหย่อนคู่สมรสตามเงื่อนไขฐานข้อมูล หากไม่เข้าเงื่อนไขให้ยกเลิกและตรวจสอบสิทธิก่อน"
ASK_CHILDREN_TEXT = "มีบุตรที่ใช้สิทธิลดหย่อนได้กี่คน? (0 ถ้าไม่มี)\nสูตรนี้สมมติว่าบุตรคนที่ 2 เป็นต้นไปเข้าเงื่อนไขสิทธิเพิ่ม (เกิดตั้งแต่ปี 2561) หากไม่ตรงให้ยกเลิกและตรวจสอบเพิ่มเติม"
ASK_OTHER_DEDUCTIONS_TEXT = "มีค่าลดหย่อนอื่นเพิ่มเติมไหม เช่น ประกันชีวิต ประกันสังคม (พิมพ์จำนวนรวมเป็นบาท หรือพิมพ์ 0)"
INVALID_NUMBER_TEXT = "กรุณาพิมพ์เป็นตัวเลขบวก (หรือ 0) เท่านั้นค่ะ/ครับ"
CANCELLED_TEXT = "ยกเลิกการคำนวณแล้วค่ะ/ครับ พิมพ์ \"คำนวณภาษี\" เมื่อพร้อมเริ่มใหม่ได้เลย"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/webhook")
async def webhook(request: Request, background_tasks: BackgroundTasks, x_line_signature: str = Header(default="")) -> dict:
    received_at = datetime.now(timezone.utc)
    body_bytes = await request.body()

    try:
        body = body_bytes.decode("utf-8")
        events = line_client.parse_webhook_events(body, x_line_signature)
    except InvalidSignatureError:
        raise HTTPException(status_code=400, detail="Invalid signature")
    except (ValueError, UnicodeError, TypeError, KeyError):
        raise HTTPException(status_code=400, detail="Invalid webhook body")

    for event in events:
        background_tasks.add_task(_process_event, event, received_at)

    return {"status": "ok"}


def _process_event(event, received_at):
    user_id = getattr(getattr(event, "source", None), "user_id", None)
    if not user_id:
        return
    with _event_locks[hash(user_id) % len(_event_locks)]:
        _handle_event_safely(event, received_at)


def _handle_event_safely(event, received_at=None) -> None:
    received_at = received_at or datetime.now(timezone.utc)
    user_id = getattr(getattr(event, "source", None), "user_id", None) or "unknown"
    intent_label = "UNKNOWN"
    success = True
    previous_state = deepcopy(state_manager.get(user_id))

    try:
        payloads, quick_reply, intent_label, success = _build_response(event, user_id)
        if payloads is None:
            return
        reply_ok = line_client.reply(event.reply_token, payloads, quick_reply)
        if not reply_ok:
            state_manager.set(user_id, previous_state)
        replied_at = datetime.now(timezone.utc) if reply_ok else None
        success = success and reply_ok
    except Exception:  # noqa: BLE001 - never let a handler bug take down the webhook
        state_manager.set(user_id, previous_state)
        logger.error("Unhandled error while processing event")
        replied_at = None
        try:
            reply_ok = line_client.reply(event.reply_token, [ERROR_TEXT])
            replied_at = datetime.now(timezone.utc) if reply_ok else None
        except Exception:  # noqa: BLE001
            logger.error("Failed to send error reply to user")
        intent_label = "ERROR"
        success = False

    try:
        system_logger.log_message(user_id, received_at, intent_label, success, replied_at)
    except Exception:
        logger.error("Unable to write message metadata")


def _build_response(event, user_id: str):
    """Returns (payloads, quick_reply, intent_label, success) or (None, ...) to skip replying."""
    if isinstance(event, FollowEvent):
        return [flex_templates.build_welcome_flex()], None, Intent.GREETING.value, True

    if isinstance(event, PostbackEvent):
        return _handle_postback(event.postback.data, user_id)

    if isinstance(event, MessageEvent) and isinstance(event.message, TextMessageContent):
        return _handle_text_message(event.message.text, user_id)

    return None, None, "UNSUPPORTED_EVENT", True


def _handle_postback(data: str, user_id: str):
    params = parse_qs(data)
    intent_code = (params.get("intent") or [None])[0]
    if intent_code == "CALCULATE_TAX_CHAT":
        state_manager.set(user_id, ConversationState(step=ConversationStep.AWAITING_YEAR))
        return ["เลือกปีภาษี (ปีที่เกิดรายได้): 2568 หรือ 2569\nปี 2569 รองรับประมาณการเงินเดือนเฉพาะสิทธิพื้นฐาน"], YEAR_QUICK_REPLY, Intent.CALCULATE_TAX_START.value, True

    if intent_code == "ASK_KNOWLEDGE_PROMPT":
        state_manager.reset(user_id)
        return ["พิมพ์คำถามเกี่ยวกับภาษีที่อยากรู้ได้เลยค่ะ/ครับ"], None, Intent.ASK_KNOWLEDGE.value, True

    try:
        intent = Intent(intent_code)
    except ValueError:
        return [FALLBACK_TEXT], None, Intent.FALLBACK.value, False

    return _handle_intent(intent, user_id, text=None)


def _handle_text_message(text: str, user_id: str):
    state = state_manager.get(user_id)

    if is_cancel_command(text):
        state_manager.reset(user_id)
        return [CANCELLED_TEXT], None, "CANCEL", True

    if state.step == ConversationStep.AWAITING_YEAR:
        return _handle_conversation_step(state, text, user_id)

    if state.step != ConversationStep.IDLE:
        contexts = {ConversationStep.AWAITING_INCOME: "income", ConversationStep.AWAITING_STATUS: "marital",
                    ConversationStep.AWAITING_CHILDREN: "children", ConversationStep.AWAITING_OTHER_DEDUCTIONS: "deductions"}
        if text.strip() not in MARITAL_STATUS_MAP and _parse_non_negative_number(text) is None:
            result = limited_answer("2569") if state.tax_year == "2569" else knowledge_qa.answer_details(text, state.last_topic or contexts.get(state.step), state.history)
            if result["confident"] or result["reason"] in ("clarify", "unsupported_year", "missing_policy"):
                state.last_topic = result["topic"]
                state.history = (state.history + [{"role": "user", "content": text[:800]}, {"role": "assistant", "content": result["answer"][:1200]}])[-6:]
                state_manager.set(user_id, state)
                return [_format_knowledge(result), "ข้อมูลที่กรอกไว้ยังอยู่ ตอบขั้นตอนเดิมต่อได้เลย หรือพิมพ์ ยกเลิก"], flex_templates.CANCEL_QUICK_REPLY, Intent.ASK_KNOWLEDGE.value, result["confident"]
        return _handle_conversation_step(state, text, user_id)

    intent = detect_intent(text)
    return _handle_intent(intent, user_id, text=text)


def _handle_intent(intent: Intent, user_id: str, text: str | None):
    if intent == Intent.GREETING:
        return [flex_templates.build_welcome_flex()], None, intent.value, True

    if intent == Intent.CALCULATE_TAX_START:
        if config.calculator_url():
            state_manager.reset(user_id)
            return [flex_templates.build_calculator_entry_flex(config.calculator_url())], None, intent.value, True
        state_manager.set(user_id, ConversationState(step=ConversationStep.AWAITING_YEAR))
        return ["เลือกปีภาษี (ปีที่เกิดรายได้): 2568 หรือ 2569\nปี 2569 รองรับประมาณการเงินเดือนเฉพาะสิทธิพื้นฐาน"], YEAR_QUICK_REPLY, intent.value, True

    if intent == Intent.ASK_DEDUCTION_LIST:
        return [flex_templates.build_deduction_list_flex()], None, intent.value, True

    if intent == Intent.ABOUT:
        return [ABOUT_TEXT], None, intent.value, True

    if intent == Intent.ASK_KNOWLEDGE:
        if text in (None, "ภาษี", "ถามคำถามภาษี", "ถามคำถามอื่น"):
            return ["พิมพ์คำถามที่สนใจได้เลย เช่น ประกันชีวิตลดหย่อนได้เท่าไหร่ หรือ ยื่นภาษีที่ไหน"], None, intent.value, True
        state = state_manager.get(user_id)
        result = knowledge_qa.answer_details(text or "", state.last_topic, state.history)
        state.last_topic = result["topic"]
        state.history = (state.history + [{"role": "user", "content": (text or "")[:800]}, {"role": "assistant", "content": result["answer"][:1200]}])[-6:]
        state_manager.set(user_id, state)
        log_intent = Intent.ASK_KNOWLEDGE.value if result["confident"] else Intent.FALLBACK.value
        return [_format_knowledge(result)], None, log_intent, result["confident"]

    return [FALLBACK_TEXT], None, Intent.FALLBACK.value, False


def _format_knowledge(result):
    answer = result["answer"]
    if result["sources"]:
        answer += "\n\nอ้างอิงฐานข้อมูลปีภาษี " + result["tax_year"]
        for source in result["sources"]:
            answer += "\n• " + source["title"]
            if source["url"]:
                answer += "\n" + source["url"]
    elif result["suggestions"]:
        answer += "\n" + "\n".join("• " + item for item in result["suggestions"])
    return answer


def _parse_non_negative_number(text: str) -> float | None:
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?", text.strip()):
        return None
    cleaned = text.strip().replace(",", "")
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if math.isfinite(value) and value >= 0 else None


def _parse_non_negative_int(text: str) -> int | None:
    value = _parse_non_negative_number(text)
    if value is None or value != int(value):
        return None
    return int(value)


YEAR_QUICK_REPLY = {"items": [{"type": "action", "action": {"type": "message", "label": "ปีภาษี " + year, "text": year}} for year in YEARS]}


def _handle_conversation_step(state: ConversationState, text: str, user_id: str):
    if state.step == ConversationStep.AWAITING_YEAR:
        year = text.strip().translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))
        if year not in YEARS:
            return ["กรุณาเลือกปีภาษี 2568 หรือ 2569 ก่อนกรอกรายได้"], YEAR_QUICK_REPLY, "CALCULATE_TAX_STEP", False
        state.tax_year = year
        state.step = ConversationStep.AWAITING_INCOME
        state_manager.set(user_id, state)
        return [YEARS[year]["notice"] + "\nรายได้เงินเดือนรวมทั้งปีกี่บาท?"], flex_templates.CANCEL_QUICK_REPLY, "CALCULATE_TAX_STEP", True

    if state.step == ConversationStep.AWAITING_INCOME:
        income = _parse_non_negative_number(text)
        if income is None:
            return [INVALID_NUMBER_TEXT, ASK_INCOME_TEXT.replace("2568", state.tax_year)], flex_templates.CANCEL_QUICK_REPLY, "CALCULATE_TAX_STEP", False
        state.income = income
        state.last_topic = None
        state.step = ConversationStep.AWAITING_STATUS
        state_manager.set(user_id, state)
        return [ASK_STATUS_TEXT], flex_templates.MARITAL_STATUS_QUICK_REPLY, "CALCULATE_TAX_STEP", True

    if state.step == ConversationStep.AWAITING_STATUS:
        marital_status = MARITAL_STATUS_MAP.get(text.strip())
        if marital_status is None:
            return ["กรุณาเลือก \"โสด\" หรือ \"สมรส\" ค่ะ/ครับ", ASK_STATUS_TEXT], flex_templates.MARITAL_STATUS_QUICK_REPLY, "CALCULATE_TAX_STEP", False
        state.marital_status = marital_status
        state.last_topic = None
        state.step = ConversationStep.AWAITING_CHILDREN
        state_manager.set(user_id, state)
        return [ASK_CHILDREN_TEXT], flex_templates.CANCEL_QUICK_REPLY, "CALCULATE_TAX_STEP", True

    if state.step == ConversationStep.AWAITING_CHILDREN:
        children_count = _parse_non_negative_int(text)
        if children_count is None:
            return [INVALID_NUMBER_TEXT, ASK_CHILDREN_TEXT], flex_templates.CANCEL_QUICK_REPLY, "CALCULATE_TAX_STEP", False
        state.children_count = children_count
        state.last_topic = None
        state.step = ConversationStep.AWAITING_OTHER_DEDUCTIONS
        state_manager.set(user_id, state)
        return ["ปี 2569 ขั้นตอนแชตนี้ยังไม่รวมค่าลดหย่อนอื่น กรุณาใส่ 0 หรือใช้เว็บฟอร์มเพื่อกรอกประกันและสิทธิพื้นฐาน" if state.tax_year == "2569" else ASK_OTHER_DEDUCTIONS_TEXT], flex_templates.CANCEL_QUICK_REPLY, "CALCULATE_TAX_STEP", True

    if state.step == ConversationStep.AWAITING_OTHER_DEDUCTIONS:
        other_deductions = _parse_non_negative_number(text)
        if other_deductions is None or (state.tax_year == "2569" and other_deductions != 0):
            return ["ปี 2569 กรุณาใส่ 0 สำหรับค่าลดหย่อนอื่น หรือใช้เว็บฟอร์ม" if state.tax_year == "2569" else INVALID_NUMBER_TEXT, ASK_OTHER_DEDUCTIONS_TEXT], flex_templates.CANCEL_QUICK_REPLY, "CALCULATE_TAX_STEP", False

        result = calculate_tax(
            annual_income=state.income,
            marital_status=state.marital_status,
            children_count=state.children_count,
            other_deductions=other_deductions,
            tax_year=state.tax_year,
        )
        state_manager.reset(user_id)
        return [flex_templates.build_tax_result_flex(result)], None, Intent.CALCULATE_TAX_START.value, True

    state_manager.reset(user_id)
    return [FALLBACK_TEXT], None, Intent.FALLBACK.value, False
