"""Local retrieval + extractive answers, the no-LLM foundation for RAG.

BM25 on Thai character n-grams retrieves candidates; full-question similarity
and curated entity aliases rerank them. Confidence scores are heuristics, not
probabilities. Answers are copied from versioned knowledge chunks, never invented.
"""
import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from rapidfuzz import fuzz
from app import help_topics

DATA = Path(__file__).resolve().parent.parent / "data"
YEAR = "2568"
FOLLOWUPS = {"อันนี้คืออะไร", "อันนี้ใช้ทำอะไร", "คืออะไร", "หมายถึงอะไร", "อธิบายเพิ่ม", "ขอตัวอย่าง", "ต้องกรอกอะไร", "ไม่เข้าใจ", "ลดหย่อนได้เท่าไหร่", "ได้เท่าไหร่", "มีเงื่อนไขอะไร", "ต้องใช้อะไรบ้าง"}
UNSURE = "ยังไม่พบข้อมูลที่ตรงพอ จึงไม่ขอสรุปให้ผิดนะครับ ลองระบุชื่อสิทธิและปีภาษี เช่น ประกันสุขภาพตนเอง ปี 2568"


def normalize(text):
    text = help_topics.normalize(text)
    for old, new in [("ต่างกันยังไง", "ต่างกันอย่างไร"), ("เท่าไร", "เท่าไหร่"), ("พ่อแม่", "บิดามารดา"),
                     ("คุณพ่อ", "บิดา"), ("คุณแม่", "มารดา"), ("สามี", "คู่สมรส"), ("ภรรยา", "คู่สมรส"),
                     ("ประกันสุภาพ", "ประกันสุขภาพ"), ("ลดหยอน", "ลดหย่อน"), ("ลูกคน", "บุตรคน"),
                     ("ให้แม่", "ให้มารดา"), ("ให้พ่อ", "ให้บิดา")]:
        text = text.replace(old, new)
    return text


def grams(text):
    text = normalize(text)
    return Counter(text[i:i+n] for n in (2, 3) for i in range(len(text)-n+1))


@dataclass(frozen=True)
class Chunk:
    id: str
    title: str
    answer: str
    aliases: tuple[str, ...]
    questions: tuple[str, ...]
    reference: str
    source: str | None = None
    topic: str | None = None
    kind: str = "knowledge"
    reviewed_on: str | None = None


@dataclass(frozen=True)
class Hit:
    chunk: Chunk
    score: float
    lexical: float
    exact: bool
    anchor: int


def amount(value):
    return f"{value:,.0f} บาท" if isinstance(value, (int, float)) else str(value)


@lru_cache(maxsize=1)
def corpus():
    kb = json.loads((DATA / "tax_knowledge_base.json").read_text(encoding="utf-8"))
    chunks = []
    from app.reviewed_knowledge import entries
    for key, item in entries().items():
        chunks.append(Chunk("reviewed:" + key, item["title"], item["answer"], (), tuple(item["questions"]),
                            "reviewed_knowledge_2568.json#" + key, item["source"], kind="reviewed",
                            reviewed_on=item["reviewed_on"]))
    for item in json.loads((DATA / "conversation_faq.json").read_text(encoding="utf-8")):
        chunks.append(Chunk("conversation:" + item["id"], item["title"], item["answer"], (), tuple(item["questions"]),
                            "conversation_faq.json#" + item["id"], item["source"]))
    for i, item in enumerate(kb["faq"]):
        chunks.append(Chunk(f"faq:{i}", item["question"], item["answer"], (), (item["question"],), f"tax_knowledge_base.json#/faq/{i}"))
    for key, item in help_topics.topics().items():
        # Tiny words like ลูก and แฟน are not sufficient evidence on their own.
        chunks.append(Chunk(f"help:{key}", item["title"], help_topics.explain(key), tuple(item["keywords"]), tuple(item["questions"]),
                            f"tax_help.json#/{key}", item["source"], key, "help"))
    aliases = {
        "เบี้ยประกันชีวิต (ตนเอง)": ("ประกันชีวิต", "เบี้ยประกันชีวิต", "ประกันชีวิตตนเอง"),
        "เบี้ยประกันสุขภาพ (ตนเอง)": ("ประกันสุขภาพ", "ประกันสุขภาพตนเอง"),
        "เบี้ยประกันสุขภาพบิดามารดา": ("ประกันสุขภาพบิดามารดา", "ประกันสุขภาพบิดา", "ประกันสุขภาพมารดา", "ประกันสุขภาพให้บิดามารดา", "ประกันสุขภาพให้มารดา", "ประกันสุขภาพให้บิดา"),
        "เบี้ยประกันชีวิตแบบบำนาญ": ("ประกันบำนาญ", "ประกันชีวิตแบบบำนาญ", "ประกันชีวิตบำนาญ"),
        "เงินสมทบประกันสังคม": ("ประกันสังคม",),
        "กองทุนรวมเพื่อการเลี้ยงชีพ (RMF)": ("rmf", "อาร์เอ็มเอฟ"),
        "กองทุน SSF (Super Savings Fund)": ("ssf",),
        "กองทุน Thai ESG": ("thai esg", "ไทยอีเอสจี"),
        "กองทุน Thai ESGX": ("thai esgx",),
        "ค่าลดหย่อนเลี้ยงดูบิดามารดา (ของตนเองหรือคู่สมรส)": ("เลี้ยงดูบิดามารดา", "ลดหย่อนบิดามารดา", "ดูแลบิดามารดา"),
        "ค่าลดหย่อนส่วนตัว": ("ลดหย่อนส่วนตัว",),
        "ค่าลดหย่อนคู่สมรส": ("ลดหย่อนคู่สมรส",),
    }
    for category, rows in kb["deductions"].items():
        if not isinstance(rows, list):
            continue
        for i, item in enumerate(rows):
            answer = f"{item['name']}: ลดหย่อนได้ {amount(item['amount_baht'])}"
            for field, label in [("unit", ""), ("condition", "เงื่อนไข: "), ("note", "หมายเหตุ: ")]:
                if item.get(field):
                    answer += "\n" + label + item[field]
            if "RMF" in item["name"] or "บำนาญ" in item["name"] or "กอช." in item["name"] or "สำรองเลี้ยงชีพ" in item["name"]:
                answer += "\n" + kb["deductions"]["combined_cap_note"]
            chunks.append(Chunk(f"deduction:{category}:{i}", item["name"], answer, (item["name"], *aliases.get(item["name"], ())), (),
                                f"tax_knowledge_base.json#/deductions/{category}/{i}", kind="deduction"))
    bracket_lines = ["อัตราภาษีเงินได้บุคคลธรรมดาแบบขั้นบันไดสะสม คิดจากเงินได้สุทธิ:"]
    for item in kb["tax_brackets"]["brackets"]:
        end = f"{item['max']:,}" if item["max"] is not None else "ขึ้นไป"
        bracket_lines.append(f"{item['min']:,}–{end} บาท: {item['rate_percent']}%")
    bracket_lines.append("คิดเฉพาะส่วนที่อยู่ในแต่ละขั้น ไม่ใช่นำอัตราสูงสุดคูณเงินได้ทั้งหมด")
    chunks.append(Chunk("rates", "อัตราภาษีขั้นบันได อัตราภาษีก้าวหน้า", "\n".join(bracket_lines), ("อัตราภาษี", "ขั้นบันได", "ภาษีก้าวหน้า", "ฐานภาษี"), ("ภาษีขั้นต่ำสุดกี่ percent", "ภาษีขั้นสูงสุดกี่ percent", "ตารางอัตราภาษีมีกี่ขั้น", "เงินได้สุทธิเท่าไหร่ถึงจะได้รับการยกเว้นภาษี (ฐาน 0-150000 บาท)"), "tax_knowledge_base.json#/tax_brackets", "https://www.rd.go.th/59668.html"))
    for i, item in enumerate(kb["expense_deduction_by_income_type"]["types"]):
        chunks.append(Chunk(f"income:{i}", item["code"] + " " + item["name"], item["code"] + " " + item["name"] + ": หักค่าใช้จ่าย" + item["deduction"],
                            (item["code"],), (), f"tax_knowledge_base.json#/expense_deduction_by_income_type/types/{i}"))
    document_aliases = [("คู่สมรส", "บุตร", "ส่วนตัว"), ("ประกันชีวิต", "ประกันสุขภาพ"), ("rmf", "thai esg"),
                        ("สำรองเลี้ยงชีพ", "กบข."), ("ดอกเบี้ยบ้าน", "ที่อยู่อาศัย"), ("บริจาค",), ("ประกันสังคม",)]
    for i, item in enumerate(kb["common_documents_required"]):
        chunks.append(Chunk(f"documents:{i}", "เอกสารสำหรับ " + item["deduction"], item["deduction"] + ": " + item["document"],
                            document_aliases[i] if i < len(document_aliases) else (item["deduction"],), (),
                            f"tax_knowledge_base.json#/common_documents_required/{i}", kind="document"))
    return tuple(chunks)


@lru_cache(maxsize=1)
def index():
    documents = corpus()
    bags = [grams(" ".join([d.title, *d.aliases, *d.questions, d.answer])) for d in documents]
    df = Counter(term for bag in bags for term in bag)
    lengths = [sum(bag.values()) for bag in bags]
    return bags, df, lengths, sum(lengths) / len(lengths)


def retrieve(question: str, limit: int = 5, *, documents_only: bool = False) -> list[Hit]:
    query = normalize(question)
    bags, df, lengths, average = index()
    query_terms = grams(query)
    results = []
    for chunk, bag, length in zip(corpus(), bags, lengths):
        if (chunk.kind == "document") != documents_only:
            continue
        lexical = 0.0
        for term in query_terms:
            tf = bag.get(term, 0)
            if tf:
                idf = math.log(1 + (len(bags) - df[term] + .5) / (df[term] + .5))
                lexical += idf * tf * 2.5 / (tf + 1.5 * (.25 + .75 * length / average))
        questions = [normalize(q) for q in (chunk.title, *chunk.questions)]
        exact = query in questions
        similarity = max(fuzz.ratio(query, q) for q in questions) / 100
        anchors = [normalize(a) for a in chunk.aliases if normalize(a) in query]
        # Do not confuse ESGX and ESG or let a generic help topic outrank a specific policy.
        anchors = [a for a in anchors if not (a == "thaiesg" and "thaiesgx" in query)]
        anchor = max((len(a) for a in anchors), default=0)
        score = .70 * similarity + .15 * lexical / (lexical + 12)
        if anchor >= 5 or any(a in ("rmf", "ssf", "บุตร") for a in anchors):
            score = max(score, (.73 if chunk.kind == "help" else .82) + min(anchor, 40) / 250)
        if similarity >= .84 and len(query) >= 8:
            score = max(score, .83 + (similarity - .84) * .4)
        if chunk.topic == "marital" and "คู่สมรส" in query and any(term in query for term in ("เงินเดือน", "เงินได้", "รายได้")):
            score = max(score, .91)
        if exact:
            score = 1.2
        results.append(Hit(chunk, score, lexical, exact, anchor))
    return sorted(results, key=lambda hit: (hit.score, hit.lexical), reverse=True)[:limit]


def response(answer, confident=False, chunks=(), suggestions=(), reason="insufficient_evidence"):
    return {"answer": answer, "confident": confident, "topic": (chunks[0].topic or chunks[0].id) if chunks else None,
            "source": chunks[0].source if chunks else None,
            "sources": [{"id": d.id, "title": d.title, "reference": d.reference, "url": d.source, "tax_year": YEAR,
                         **({"reviewed_on": d.reviewed_on} if d.reviewed_on else {})} for d in chunks],
            "suggestions": list(suggestions), "tax_year": YEAR, "mode": "local_extractive", "reason": reason}


def answer(question: str, context: str | None = None) -> dict:
    query = normalize(question)
    if len(query) < 3 or len(question) > 800:
        return response(UNSURE)
    # Do not silently answer a current/future-year question using old figures.
    requested = re.findall(r"ปีภาษี(25\d{2}|20\d{2})", query)
    requested += re.findall(r"(?:ยื่นภาษี|receipt|esg|esgx)(25\d{2}|20\d{2})(?!\d|บาท)", query)
    if "เกิด" not in query:
        requested += re.findall(r"ปี(25\d{2}|20\d{2})", query)
    if any((int(y) + 543 if int(y) < 2500 else int(y)) != int(YEAR) for y in requested) or any(w in query for w in ("ปีนี้", "ปีล่าสุด", "ปัจจุบัน")):
        return response("ฐานข้อมูลนี้อ้างอิงปีภาษี 2568 ยังยืนยันสิทธิและวงเงินของปีที่ถามไม่ได้ กรุณาตรวจข้อมูลปีนั้นจากกรมสรรพากร หรือระบุว่าต้องการข้อมูลปี 2568", reason="unsupported_year")
    from app.reviewed_knowledge import topic, clarification
    selected_topic = topic(query)
    if selected_topic:
        needs_details = clarification(query)
        if needs_details:
            return response(needs_details, reason="clarify")
        selected = next(d for d in corpus() if d.id == "reviewed:" + selected_topic)
        return response(selected.answer, True, (selected,), reason="reviewed")
    if query in ("สอบถาม", "สอบถามหน่อย", "ถามหน่อย", "มีคำถาม"):
        return response("ถามได้เลยครับ เช่น ‘ภาษีคืออะไร’ ‘เงินเดือน 25000 เสียภาษีไหม’ หรือ ‘ประกันชีวิตลดหย่อนได้เท่าไหร่’", reason="clarify")
    if query in ("ติดต่อเจ้าหน้าที่", "ขอคุยกับแอดมิน", "คุยกับคน", "คุยกับคนจริง"):
        return response("ขณะนี้บอทยังไม่มีระบบส่งต่อเจ้าหน้าที่อัตโนมัติครับ หากต้องการคำวินิจฉัยเฉพาะกรณี ติดต่อกรมสรรพากรผ่านช่องทางบน www.rd.go.th", reason="clarify")
    if any(w in query for w in ("หมดเขต", "หมดเขท", "ถึงวันไหน", "ค่าปรับ", "ยื่นภาษีช้า", "เกินกำหนด")):
        return response("ขอปีภาษีและช่องทางยื่น (ออนไลน์หรือกระดาษ) ก่อนครับ กำหนดเวลาและการขยายเวลาอาจต่างกัน ส่วนการยื่นล่าช้าต้องตรวจทั้งภาษีค้างและระยะเวลาที่ล่าช้า จึงยังระบุวันสุดท้ายหรือค่าปรับแน่นอนจากข้อมูลนี้ไม่ได้", reason="clarify")
    if any(w in query for w in ("บ้านหลังแรก", "easy", "ช้อปดีมีคืน")):
        return response("มาตรการนี้ต้องตรวจชื่อโครงการ ปีภาษี วันที่จ่าย และเงื่อนไขเอกสารครับ ฐานข้อมูลยังไม่มีรายละเอียดครบ จึงไม่ใช้วงเงินโครงการอื่นมาตอบแทน", reason="missing_policy")
    if query in ("สวัสดิการ", "ประกันลดหย่อน", "หักลดหย่อน", "กองทุนเพื่อการออมใช้ลดหย่อนภาษีได้ไหม"):
        return response("หมายถึงสิทธิรายการไหนครับ? เช่น ประกันชีวิต ประกันสุขภาพ SSF หรือกองทุนการออมแห่งชาติ แต่ละรายการใช้เงื่อนไขต่างกัน", reason="clarify")
    if "บริจาค" in query and any(w in query for w in ("โรงเรียน", "โรงพยาบาล")):
        return response("สิทธิบริจาค 2 เท่าไม่ได้ใช้กับทุกโรงเรียนหรือทุกโรงพยาบาลโดยอัตโนมัติครับ ขอชื่อหน่วยรับบริจาค ปีที่บริจาค และวิธีบริจาค/หลักฐาน e-Donation เพื่อตรวจว่าเข้ามาตรการใดก่อน", reason="clarify")
    if "จ่ายภาษีเพิ่ม" in query:
        return response("ต้องเปรียบเทียบภาษีทั้งปีหลังใช้สิทธิ กับภาษีที่ถูกหัก ณ ที่จ่ายไปแล้วครับ ขอรายได้รวมทั้งปี ค่าลดหย่อน และยอดหัก ณ ที่จ่ายจากใบ 50 ทวิก่อน จึงบอกยอดเพิ่มหรือคืนได้", reason="clarify")
    from app.quick_estimate import estimate
    estimated = estimate(query)
    if estimated:
        if estimated.startswith(("ตัวอย่างประมาณการ", "ปีภาษี 2568")):
            chunk = Chunk("estimate", "ประมาณการจากสูตรภาษี", estimated, (), (), "app/quick_estimate.py", "https://www.rd.go.th/59668.html")
            result = response(estimated, True, (chunk,), reason="calculated")
            result["mode"] = "deterministic_calculation"
            result["topic"] = None
            return result
        return response(estimated, reason="clarify")
    if query in FOLLOWUPS:
        chunk = next((d for d in corpus() if context in (d.id, d.topic) and context is not None), None)
        if chunk:
            return response(chunk.answer, True, (chunk,), reason="context")
        return response("หมายถึงช่องหรือสิทธิไหนครับ เช่น สถานะสมรส ประกันสุขภาพ หรือค่าลดหย่อนอื่น?", suggestions=("โสดกับสมรสต่างกันอย่างไร", "ค่าลดหย่อนคืออะไร"), reason="clarify")
    if any(term in query for term in ("เวนคืน", "ยกเลิกประกัน", "ผิดเงื่อนไข", "ขายก่อนกำหนด")):
        return response("ฐานข้อมูลยังไม่มีรายละเอียดผลทางภาษีของการยกเลิกหรือผิดเงื่อนไขสิทธินี้ครบถ้วน จึงยังสรุปผลให้ไม่ได้ กรุณาตรวจกรมสรรพากรหรือผู้ให้บริการสิทธินั้นโดยตรง", reason="missing_policy")
    reviewed = retrieve(question)[0]
    if reviewed.exact and reviewed.chunk.id.startswith("conversation:"):
        return response(reviewed.chunk.answer, True, (reviewed.chunk,), reason="exact")
    if any(term in query for term in ("เอกสาร", "หลักฐาน", "ใบรับรอง", "ใบเสร็จ")):
        doc_hits = retrieve(question, documents_only=True)
        supported = [hit.chunk for hit in doc_hits if hit.anchor >= 3]
        if supported:
            chosen = tuple(supported[:2])
            return response("เอกสารประกอบสิทธิที่ระบุไว้ในฐานข้อมูล:\n" + "\n".join(d.answer for d in chosen), True, chosen, reason="documents")
        return response("ต้องการเอกสารประกอบสิทธิรายการไหนครับ?", suggestions=("เอกสารประกันชีวิต", "เอกสารประกันสังคม", "เอกสาร RMF"), reason="clarify")
    policy_id = None
    if "ประกัน" not in query and "บิดามารดา" in query:
        policy_id = "deduction:personal_and_family:5"
    elif "ผู้พิการ" in query:
        policy_id = "deduction:personal_and_family:6"
    elif "คู่สมรสไม่มีรายได้" in query and "ลดหย่อน" in query and "ประกัน" not in query:
        policy_id = "deduction:personal_and_family:1"
    elif any(w in query for w in ("กบข.", "สำรองเลี้ยงชีพ")) and not any(w in query for w in ("rmf", "ssf", "thaiesg")):
        policy_id = "deduction:insurance_and_investment:6"
    if policy_id:
        selected = next(d for d in corpus() if d.id == policy_id)
        return response(selected.answer, True, (selected,), reason="retrieved")
    hits = retrieve(question)
    best = hits[0]
    # An exact reviewed FAQ/title is preferred over broad rules.
    if best.exact:
        return response(best.chunk.answer, True, (best.chunk,), reason="exact")
    # A policy for a different insured person must not be substituted for a missing policy.
    if "ประกัน" in query and "คู่สมรส" in query:
        return response("ถามถึงประกันของคู่สมรสใช่ไหมครับ? ฐานข้อมูลตอนนี้มีประกันตนเองและบิดามารดา แต่ยังไม่มีเงื่อนไขประกันคู่สมรสที่ตรวจสอบครบ จึงไม่ใช้วงเงินของตนเองมาตอบแทน", reason="missing_policy")
    if query in ("ประกัน", "ประกันลดหย่อนได้เท่าไหร่", "กองทุน", "ลดหย่อนได้เท่าไหร่", "ลดหย่อน"):
        return response("ต้องการถามสิทธิรายการไหนครับ? แต่ละรายการมีวงเงินและเงื่อนไขต่างกัน", suggestions=("ประกันชีวิตตนเอง", "ประกันสุขภาพตนเอง", "ประกันสุขภาพบิดามารดา", "RMF"), reason="clarify")
    if any(word in query for word in ("ต่างกัน", "เปรียบเทียบ", "กับ")):
        specific = [h for h in hits if h.chunk.kind == "deduction" and h.anchor >= 5 and h.score >= .84]
        if len(specific) >= 2 and not any(w in query for w in ("บิดา", "มารดา", "บำนาญ")):
            chosen = tuple(h.chunk for h in specific[:2])
            return response("ข้อมูลแต่ละรายการ (ต้องตรวจเงื่อนไขและเพดานรวมด้วย):\n\n" + "\n\n".join(d.answer for d in chosen), True, chosen, reason="comparison")
    if best.score < .72:
        return response(UNSURE, suggestions=("โสดกับสมรสต่างกันอย่างไร", "ค่าลดหย่อนคืออะไร", "เงินได้สุทธิคืออะไร"))
    if len(hits) > 1 and best.score - hits[1].score < .035 and best.anchor < hits[1].anchor + 5 and best.chunk.kind != "help":
        return response("คำถามนี้อาจหมายถึงหลายรายการ ช่วยเลือกหัวข้อที่ต้องการครับ", suggestions=tuple(h.chunk.title for h in hits[:3]), reason="clarify")
    return response(best.chunk.answer, True, (best.chunk,), reason="retrieved")
