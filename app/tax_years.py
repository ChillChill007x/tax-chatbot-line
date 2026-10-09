"""Explicit salary-calculation scope; never relabel the 2568 knowledge corpus."""
YEARS = {
    "2568": {"social_security_cap": 9000, "notice": "รายได้ปี 2568 ยื่นประจำปีในปี 2569"},
    "2569": {"social_security_cap": 10500, "notice": "ประมาณการรายได้ปี 2569 ยื่นประจำปีในปี 2570 • รองรับสิทธิพื้นฐานเงินเดือน ยังไม่รวมเงินบริจาคและมาตรการลดหย่อนพิเศษ"},
}


def validate_scope(year, other=0, double=0, general=0):
    if year not in YEARS:
        raise ValueError("เลือกปีภาษี 2568 หรือ 2569")
    if year == "2569" and any((other, double, general)):
        raise ValueError("ปี 2569 ยังไม่รองรับค่าลดหย่อนอื่นและเงินบริจาค กรุณาใช้เฉพาะสิทธิพื้นฐานที่แยกช่องไว้")


def limited_answer(year):
    return {"answer": f"ปีภาษี {year}: ขณะนี้รองรับประมาณการเงินเดือนในเครื่องคำนวณ โดยเลือกปีที่ต้องการก่อนกรอก ส่วนคำตอบเรื่องสิทธิและมาตรการเฉพาะปี 2569 ยังตรวจไม่ครบ จึงยังไม่นำข้อมูลปี 2568 มายืนยันสิทธิครับ",
            "confident": False, "reason": "unsupported_year", "topic": None,
            "tax_year": year, "sources": [], "source": None, "suggestions": []}
