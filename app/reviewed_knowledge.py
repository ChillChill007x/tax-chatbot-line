"""Routes for reviewed additions; intake files are never executable instructions."""
import json
import re
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def entries():
    path = Path(__file__).resolve().parents[1] / "data/reviewed_knowledge_2568.json"
    items = json.loads(path.read_text(encoding="utf-8-sig"))
    return {item["id"]: item for item in items}


def topic(query):
    """Narrow domain routing ahead of generic calculation/receipt keyword guards.

    Return only principles, never nearest-neighbour numeric example answers.
    The caller must apply tax-year and length guards first.
    """
    has = lambda *words: any(word in query for word in words)
    if has("ต่างประเทศ") and has("เงินได้", "รายได้", "โอนเงิน", "นำเงิน", "นำเข้า", "เสียภาษี"):
        return "foreign-income"
    if has("ค่าฝากครรภ์", "ค่าคลอด", "คลอดลูกแฝด", "คลอดบุตรแฝด"):
        return "maternity"
    if has("esgx", "อีเอสจีเอ็กซ์"):
        return "thai-esgx"
    if has("คืนภาษี", "คืนเงินภาษี", "ภาษีคืน") and has("สถานะ", "ติดตาม", "กี่วัน", "เมื่อไหร่", "ยังไม่ได้", "เอกสาร"):
        return "refund-status"
    if has("หักณที่จ่าย", "หักภาษีณที่จ่าย", "ถูกหัก3%", "โดนหัก3%") and has("จบ", "คืน", "ยื่น", "สุดท้าย"):
        return "withholding-credit"
    if has("ฟรีแลนซ์", "รับเขียนเว็บ", "รับออกแบบ") and has("ค่าใช้จ่าย", "หักเหมา", "40(2)", "40(8)", "ประเภทเงินได้"):
        return "freelance-classification"
    if has("easyereceipt", "easye-receipt", "อีซี่อีรีซีท", "e-receipt"):
        return "easy-receipt"
    if has("ผ่อนภาษี", "ผ่อนชำระภาษี", "แบ่งจ่ายภาษี") or ("ภาษี" in query and has("ผ่อน", "งวด")):
        return "installment"
    if has("vat", "แวต", "ภาษีมูลค่าเพิ่ม") and has("จด", "รายรับ", "เกณฑ์", "ระวัง"):
        return "vat-registration"
    if has("ครึ่งปี", "ภงด94", "ภ.ง.ด.94"):
        # No specific filing dates or penalties are verified for PND94 here.
        if has("หมดเขต", "ถึงวันไหน", "ค่าปรับ", "วันสุดท้าย", "วันที่"):
            return None
        return "half-year"
    if has("ถึงวันไหน", "หมดเขต", "วันสุดท้าย", "กำหนดยื่น", "ยื่นได้ถึง", "ยื่นภาษีเมื่อไหร่"):
        if not has("ค่าปรับ", "ยื่นช้า", "เกินกำหนด") and re.search(r"(?:2568|2025)", query):
            return "filing-deadline"
        return None
    if (has("แบบไหน", "แบบอะไร", "ภงด90", "ภงด91", "ภ.ง.ด.90", "ภ.ง.ด.91")
            and has("เงินเดือน", "ฟรีแลนซ์", "ต่างกัน", "ใช้", "เลือก")):
        return "filing-forms"
    if has("ต้องยื่น", "เกณฑ์ยื่น", "หน้าที่ยื่น") and not has("เอกสาร", "ที่ไหน", "ครึ่งปี"):
        return "filing-threshold"
    if has("ค่าเช่า", "ให้เช่า") and has("ค่าใช้จ่าย", "หักเหมา"):
        return "rental-expense"
    if "ค่าใช้จ่าย" in query and (("40(1)" in query and "40(2)" in query) or ("เงินเดือน" in query and "ค่านายหน้า" in query)):
        return "salary-expense"
    if "ปีภาษี" in query and has("คือช่วง", "หมายถึงปี", "คือปี"):
        return "tax-year"
    return None


def clarification(query):
    """Avoid certifying individual special-policy eligibility from a generic cap."""
    if topic(query) == "thai-esgx" and any(w in query for w in ("ซื้อ", "สับเปลี่ยน", "ลงทุน")):
        if re.search(r"\d", re.sub(r"2568|2025", "", query)) or "ได้ไหม" in query:
            return "ขอแยกก่อนว่าเป็นเงินซื้อ Thai ESGX ใหม่ หรือสับเปลี่ยน LTF พร้อมวันที่ทำรายการ ยอดเงิน และเงินได้ที่เสียภาษีครับ กรณีสับเปลี่ยนต้องตรวจหน่วย LTF ที่ถือและเงื่อนไขการโอนทั้งหมด จึงจะสรุปสิทธิรายบุคคลได้"
    if topic(query) == "easy-receipt":
        # Version number and year are not purchases. Other numbers may be amounts/dates.
        remainder = re.sub(r"2\.0|2568|2025", "", query)
        if re.search(r"\d", remainder) or any(w in query for w in ("ซื้อ", "ใช้สิทธิได้ไหม")):
            return "ขอวันที่ซื้อ รายการสินค้า/บริการ ยอดจ่ายแยกทั่วไปกับ OTOP/วิสาหกิจที่เข้าเกณฑ์ และชนิดเอกสารก่อนครับ จึงจะตรวจสิทธิ Easy E-Receipt 2.0 ปี 2568 ของคุณได้ ไม่ใช่ทุกยอดซื้อจะลดหย่อนได้เต็มวงเงิน"
    return None
