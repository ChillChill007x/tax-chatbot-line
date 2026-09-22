# REQUIREMENTS — แชตบอตภาษีเงินได้บุคคลธรรมดาบน LINE
**สำหรับส่งต่อให้ Claude Code ใช้เป็น spec ในการลงมือสร้างโปรเจกต์เต็มรูปแบบ**

---

## 0. สรุปโครงการ (Executive Summary)

สร้างแชตบอตบน **LINE Official Account** ที่ทำหน้าที่ 3 อย่าง: (1) ให้ความรู้เรื่องภาษีเงินได้บุคคลธรรมดา (2) แนะนำสิทธิค่าลดหย่อน (3) คำนวณภาษีเบื้องต้นจากข้อมูลรายได้ของผู้ใช้ ส่วนติดต่อผู้ใช้ต้องสวยงาม ใช้งานง่าย ตอบสนองเร็ว และวัดผลได้ (accuracy, response time, satisfaction) ตามที่ระบุในข้อเสนอโครงงาน

**ทีม:** 6 คน | **เวลา:** 7 สัปดาห์ | **งบประมาณ:** 1,200 บาท (ในนี้ 400 บาทเป็นค่า Server/LINE API) | **กลุ่มตัวอย่างทดสอบ:** 430 คน

**หลักการออกแบบที่ผูกกับงบประมาณ:** ห้ามพึ่งพา LLM API แบบมีค่าใช้จ่ายต่อ request เป็นแกนหลัก ให้ใช้ **Rule-based Intent Matching + Deterministic Calculation Engine** เป็นสมองหลัก (แม่นยำ ควบคุมได้ ตรวจสอบผ่าน Test Cases ได้ง่าย ไม่มีต้นทุนต่อข้อความ) โดยฐานความรู้ทั้งหมดใช้ไฟล์ `tax_knowledge_base.json` ที่เตรียมไว้แล้ว (แนบมาพร้อม requirement นี้ — ให้ Claude Code วางไว้ที่ `data/tax_knowledge_base.json`)

---

## 1. เป้าหมายและเกณฑ์ความสำเร็จ (Goals & Acceptance Criteria)

| เป้าหมาย | วัดผลด้วย | เกณฑ์ผ่าน |
|---|---|---|
| ตอบคำถามความรู้ภาษีถูกต้อง | Test Cases 20 ข้อ | ≥ 90% ถูกต้อง (18/20) |
| คำนวณภาษีถูกต้อง | เทียบผลกับคำนวณมือ/สเปรดชีต | ตรงกัน 100% สำหรับกรณี 40(1) เงินเดือน |
| ตอบสนองเร็ว | System Log เก็บ response time | เฉลี่ย < 2 วินาทีต่อข้อความ |
| UI สวยงาม ใช้งานง่าย | แบบสอบถามความพึงพอใจ (Likert 1–5) | ค่าเฉลี่ยแต่ละข้อ ≥ 3.5 |
| ระบบเสถียร ใช้งานได้ตลอดช่วงทดลอง 2 สัปดาห์ | Uptime จาก hosting log | ไม่ล่มระหว่างกลุ่มตัวอย่างใช้งาน |

---

## 2. Tech Stack (ตัดสินใจแล้ว — ไม่ต้องเลือกใหม่)

| ส่วน | เทคโนโลยี | เหตุผล |
|---|---|---|
| ภาษา/Framework backend | **Python 3.11+ / FastAPI** | เร็ว, async รองรับ webhook, เอกสารดี, ทีมมีพื้นฐาน Python จากคอร์ส AI/ML |
| LINE SDK | `line-bot-sdk` (Python, v3) | SDK ทางการจาก LINE |
| Web server | `uvicorn` (ASGI) | มาตรฐานคู่กับ FastAPI |
| ฐานข้อมูล | **SQLite** ผ่าน `sqlite3` (built-in) หรือ `SQLAlchemy` | ไม่มีค่าใช้จ่าย ไม่ต้องตั้งเซิร์ฟเวอร์แยก พอสำหรับ scope โครงงาน |
| การจับ intent | Rule-based: keyword matching + `rapidfuzz` (fuzzy string matching) | ควบคุมผลลัพธ์ได้ ไม่มีต้นทุนต่อ request |
| Hosting | **Render.com** (Web Service, free/starter tier) — ทางเลือกสำรอง: Railway.app | มี HTTPS ให้อัตโนมัติ, deploy จาก GitHub ได้ตรง, free tier พอสำหรับช่วงทดลอง |
| Repo/versioning | GitHub (private repo) | ทีม 6 คนทำงานคู่ขนาน |
| Rich Menu / Flex Message assets | สร้างด้วย Figma หรือ Canva แล้ว export PNG | ตามที่ระบุใน spec ข้อ 6 |

**ห้ามเปลี่ยน stack กลางทาง** เว้นแต่ติดปัญหาทางเทคนิคที่แก้ไม่ได้จริง — ให้ยึด spec นี้เพื่อให้งานทั้ง 6 คนต่อกันได้

---

## 3. สถาปัตยกรรมระบบ (System Architecture)

```
[ผู้ใช้ LINE] 
     │  ส่งข้อความ
     ▼
[LINE Platform] ──POST webhook (HTTPS)──▶ [FastAPI app บน Render]
                                                │
                                                ├─▶ [Intent Router] ── จับ intent จากข้อความ
                                                │        │
                                                │        ├─▶ [Knowledge QA Module] ── ค้นจาก tax_knowledge_base.json
                                                │        ├─▶ [Tax Calculator Module] ── ฟังก์ชันคำนวณภาษีล้วน (pure function)
                                                │        ├─▶ [Conversation State Manager] ── เก็บ state การคำนวณหลายขั้นตอนต่อ userId
                                                │        └─▶ [Fallback Handler] ── ตอบเมื่อไม่เข้าใจ
                                                │
                                                ├─▶ [System Log Writer] ── บันทึกเวลา request/response ลง SQLite
                                                │
                                                └─▶ [LINE Reply API] ── ส่งข้อความ/Flex Message กลับ
```

---

## 4. โครงสร้างโฟลเดอร์ (File Structure — ให้ Claude Code สร้างตามนี้)

```
tax-chatbot-line/
├── app/
│   ├── main.py                  # FastAPI entrypoint + webhook route
│   ├── config.py                # โหลด environment variables
│   ├── line_client.py           # wrapper เรียก LINE Messaging API
│   ├── intent_router.py         # จับ intent จากข้อความผู้ใช้
│   ├── conversation_state.py    # state machine ต่อ userId (in-memory dict + TTL)
│   ├── tax_calculator.py        # ฟังก์ชันคำนวณภาษีล้วน (unit-testable, ไม่ผูกกับ LINE)
│   ├── knowledge_qa.py          # ค้นคำตอบความรู้จาก knowledge base
│   ├── flex_templates.py        # สร้าง Flex Message JSON (การ์ดผลคำนวณ, เมนู ฯลฯ)
│   ├── logger.py                # เขียน System Log ลง SQLite
│   └── db.py                    # เชื่อมต่อ + schema SQLite
├── data/
│   └── tax_knowledge_base.json  # ฐานความรู้ (ใช้ไฟล์ที่เตรียมไว้แล้ว — ห้ามแก้โครงสร้าง key)
├── tests/
│   ├── test_tax_calculator.py   # unit test สูตรคำนวณ (pytest)
│   ├── test_intent_router.py    # unit test การจับ intent
│   └── test_cases_20.json       # 20 Test Cases ตามข้อเสนอโครงงาน (ดูข้อ 9)
├── assets/
│   ├── rich_menu.png            # 2500x1686px (ดูสเปกข้อ 6.2)
│   └── flex_preview/            # ภาพตัวอย่าง Flex Message สำหรับรีวิวก่อน deploy
├── requirements.txt
├── .env.example
├── render.yaml                  # deploy config สำหรับ Render
└── README.md                    # วิธีรันโปรเจกต์ + วิธี deploy
```

---

## 5. Environment Variables

| ตัวแปร | คำอธิบาย | ตัวอย่าง |
|---|---|---|
| `LINE_CHANNEL_ACCESS_TOKEN` | จาก LINE Developers Console | (secret) |
| `LINE_CHANNEL_SECRET` | จาก LINE Developers Console | (secret) |
| `DATABASE_URL` | path ไฟล์ SQLite | `sqlite:///./data/app.db` |
| `LOG_LEVEL` | ระดับ log | `INFO` |
| `PORT` | พอร์ตที่ Render กำหนดให้ | (Render ตั้งอัตโนมัติ) |

ให้สร้างไฟล์ `.env.example` (ไม่ใส่ค่าจริง) และ `.gitignore` ที่กัน `.env` ไม่ให้หลุดขึ้น GitHub

---

## 6. Functional Requirements แบบละเอียด

### 6.1 Webhook & Message Handling
- Endpoint: `POST /webhook` รับ event จาก LINE (ต้องตรวจสอบ `X-Line-Signature` header ด้วย channel secret ทุกครั้ง — ปฏิเสธ request ที่ signature ไม่ถูกต้อง)
- รองรับ event type: `message` (text), `follow` (ผู้ใช้เพิ่มเพื่อน), `postback` (กดปุ่มใน Flex Message/Rich Menu)
- เมื่อ `follow` event เกิดขึ้น → ส่งข้อความต้อนรับ + อธิบายฟังก์ชันหลัก 3 อย่าง (ให้ความรู้ / คำนวณภาษี / ถามลดหย่อน) พร้อมปุ่มลัด (Quick Reply หรือ Flex)
- ต้องตอบกลับ LINE platform ด้วย HTTP 200 ภายใน timeout ของ LINE (ปกติ < 10 วิ) — งานหนักให้ทำแบบ async ไม่บล็อก response

### 6.2 Rich Menu
- ขนาดภาพ: **2500 x 1686 px** (full เมนู 6 ช่อง) หรือ 2500 x 843 px (compact)
- ปุ่มที่ต้องมี: **"คำนวณภาษี"**, **"ถามคำถามภาษี"**, **"ค่าลดหย่อนมีอะไรบ้าง"**, **"เกี่ยวกับเรา"**
- แต่ละปุ่ม map เป็น postback action ส่ง `intent` code ที่ intent_router.py รู้จักตรงๆ (ไม่ต้องผ่าน keyword matching ซ้ำ)
- ตั้งเป็น **default rich menu** ผ่าน LINE Messaging API ตอน deploy (ทำสคริปต์ `scripts/set_rich_menu.py` แยกไว้ให้รันครั้งเดียว)

### 6.3 Intent Router (สมองจับความเข้าใจ)
รองรับ intent อย่างน้อยต่อไปนี้ (ตั้งเป็น enum ในโค้ด):

| Intent | ตัวอย่างคำกระตุ้น | การทำงาน |
|---|---|---|
| `GREETING` | "สวัสดี", "หวัดดี" | ทักทาย + แนะนำเมนู |
| `CALCULATE_TAX_START` | "คำนวณภาษี", "อยากรู้ว่าต้องเสียภาษีเท่าไหร่" | เริ่ม conversation flow ข้อ 6.4 |
| `ASK_DEDUCTION_LIST` | "ค่าลดหย่อนมีอะไรบ้าง", "ลดหย่อนอะไรได้บ้าง" | ส่ง Flex Message สรุปหมวดลดหย่อน (จาก `deductions` ใน knowledge base) |
| `ASK_KNOWLEDGE` | คำถามทั่วไปเกี่ยวกับภาษี (ไม่ match กับ intent อื่น) | ส่งเข้า `knowledge_qa.py` ค้นคำตอบจาก `faq` และเนื้อหาความรู้ |
| `ABOUT` | "เกี่ยวกับเรา", "บอทนี้คืออะไร" | อธิบายวัตถุประสงค์โครงงาน |
| `FALLBACK` | ข้อความที่จับ intent ไม่ได้เลย | ตอบขอโทษ + แนะนำคำสั่งที่ใช้ได้ + ปุ่มเมนู |

**วิธีจับ intent:** ทำ keyword dictionary ต่อ intent ก่อน (exact/substring match) → ถ้าไม่ match ให้ใช้ `rapidfuzz.fuzz.partial_ratio` เทียบกับ keyword set แต่ละ intent, เลือก intent ที่คะแนนสูงสุดถ้าคะแนน ≥ 70 → ถ้ายังไม่ถึง threshold ให้ตกไปที่ `ASK_KNOWLEDGE` (พยายามค้นความรู้ก่อน fallback เต็มรูปแบบ)

### 6.4 Conversation Flow: คำนวณภาษี (Multi-turn)
State machine ต่อ `userId` (เก็บใน `conversation_state.py` เป็น dict ในหน่วยความจำ พร้อม timestamp, หมดอายุอัตโนมัติหลังไม่มีการตอบกลับ 15 นาที):

```
IDLE
  → (intent = CALCULATE_TAX_START)
AWAITING_INCOME          "รายได้รวมทั้งปีของคุณกี่บาท? (พิมพ์ตัวเลข เช่น 360000)"
  → รับตัวเลข, validate เป็นบวก, เก็บ state.income
AWAITING_STATUS           Quick Reply: [โสด] [สมรส]
  → เก็บ state.marital_status
AWAITING_CHILDREN         "มีบุตรที่ใช้สิทธิลดหย่อนได้กี่คน? (พิมพ์ 0 ถ้าไม่มี)"
  → เก็บ state.children_count
AWAITING_OTHER_DEDUCTIONS "มีค่าลดหย่อนอื่นเพิ่มเติมไหม เช่น ประกันชีวิต ประกันสังคม (พิมพ์จำนวนรวมเป็นบาท หรือพิมพ์ 0)"
  → เก็บ state.other_deductions
CALCULATE
  → เรียก tax_calculator.calculate_tax(...)
  → ส่งผลลัพธ์เป็น Flex Message (ดู 6.6) + ล้าง state กลับเป็น IDLE
```
- ทุกขั้นตอนต้อง validate input (ถ้าผู้ใช้พิมพ์ข้อความที่ไม่ใช่ตัวเลขในขั้นที่ต้องการตัวเลข → ตอบขอให้พิมพ์ใหม่ ไม่ crash และไม่เปลี่ยน state)
- ต้องมีคำสั่ง "ยกเลิก" ที่ใช้ได้ทุก state เพื่อออกจาก flow กลับ IDLE

### 6.5 Tax Calculator (หัวใจของระบบ — ต้องแม่นยำ 100%)
ไฟล์ `app/tax_calculator.py` ต้องเป็น **pure function ไม่ผูกกับ LINE หรือ FastAPI** เพื่อให้ unit test ได้ตรงไปตรงมา

```python
def calculate_tax(
    annual_income: float,
    marital_status: str,       # "single" | "married"
    children_count: int,
    other_deductions: float,   # ยอดรวมค่าลดหย่อนอื่นๆ ที่ผู้ใช้กรอกเอง
) -> dict:
    """
    คำนวณตามสูตรใน data/tax_knowledge_base.json:
    1. หักค่าใช้จ่ายเหมา 50% ของรายได้ แต่ไม่เกิน 100,000 บาท (กรณี 40(1) เงินเดือน)
    2. หักค่าลดหย่อนส่วนตัว 60,000 บาทเสมอ
       + คู่สมรส 60,000 บาท ถ้า marital_status == "married"
       + บุตรคนแรก 30,000 บาท, บุตรคนที่ 2 เป็นต้นไปคนละ 60,000 บาท
       + other_deductions ตามที่ผู้ใช้กรอก
    3. เงินได้สุทธิ = รายได้ - ค่าใช้จ่าย - ค่าลดหย่อนรวม (ต้องไม่ติดลบ ถ้าติดลบให้ = 0)
    4. คำนวณภาษีแบบขั้นบันไดสะสมตาม tax_brackets ใน knowledge base (ห้าม hardcode ตัวเลขซ้ำ
       ในโค้ด — ให้อ่านจาก data/tax_knowledge_base.json ตอน import เพื่อให้แก้ที่เดียวพอ)

    คืนค่า dict:
    {
        "gross_income": float,
        "expense_deduction": float,
        "total_deductions": float,
        "net_income": float,
        "tax_by_bracket": [ {"range": "150,001-300,000", "rate": 5, "tax": 7500.0}, ... ],  # เฉพาะขั้นที่มีภาษี
        "total_tax": float,
        "effective_rate_percent": float   # total_tax / gross_income * 100
    }
    """
```
**Edge cases ที่ต้อง unit test ครอบคลุม:**
- รายได้ = 0 → ภาษี = 0
- รายได้ต่ำกว่าเกณฑ์ยกเว้น (เงินได้สุทธิ ≤ 150,000) → ภาษี = 0
- รายได้สูงมาก (ข้ามหลายขั้นบันได) → ต้องคำนวณสะสมถูกทุกขั้น
- ค่าลดหย่อนรวมมากกว่ารายได้หลังหักค่าใช้จ่าย → เงินได้สุทธิ = 0 ไม่ติดลบ
- ทศนิยม/การปัดเศษ → ปัดเป็นจำนวนเต็มบาทตอนแสดงผล (ใช้ `round()` เฉพาะตอนแสดงผล ไม่ปัดระหว่างคำนวณ)

**ตัวอย่างอ้างอิงที่ต้องผ่าน (จาก tax_knowledge_base.json → calculation_formula.worked_example):**
รายได้ 480,000, โสด, ไม่มีบุตร, other_deductions = 9,000 (ประกันสังคม) → ผลลัพธ์ total_tax ต้อง = **8,600 บาทถ้วน**

### 6.6 Flex Message — การ์ดผลคำนวณภาษี
ต้องออกแบบเป็น Flex Message (ไม่ใช่ข้อความ plain text) แสดง:
- เงินได้สุทธิ
- ยอดภาษีที่ต้องชำระ (ตัวใหญ่ เด่น)
- อัตราภาษีเฉลี่ย (effective rate)
- ปุ่ม "คำนวณใหม่" และ "ถามคำถามอื่น"

โครง Flex Message (bubble) ตัวอย่างที่ Claude Code ใช้เป็นจุดเริ่มต้นได้:
```json
{
  "type": "bubble",
  "header": { "type": "box", "layout": "vertical", "contents": [
    { "type": "text", "text": "ผลการคำนวณภาษี", "weight": "bold", "size": "lg", "color": "#ffffff" }
  ], "backgroundColor": "#1DB446" },
  "body": { "type": "box", "layout": "vertical", "spacing": "md", "contents": [
    { "type": "box", "layout": "baseline", "contents": [
      { "type": "text", "text": "เงินได้สุทธิ", "size": "sm", "color": "#888888", "flex": 3 },
      { "type": "text", "text": "{net_income} บาท", "size": "sm", "align": "end", "flex": 4 }
    ]},
    { "type": "separator" },
    { "type": "box", "layout": "vertical", "contents": [
      { "type": "text", "text": "ภาษีที่ต้องชำระ", "size": "sm", "color": "#888888" },
      { "type": "text", "text": "{total_tax} บาท", "size": "xxl", "weight": "bold", "color": "#1DB446" }
    ]}
  ]},
  "footer": { "type": "box", "layout": "horizontal", "spacing": "sm", "contents": [
    { "type": "button", "style": "primary", "action": { "type": "postback", "label": "คำนวณใหม่", "data": "intent=CALCULATE_TAX_START" }},
    { "type": "button", "style": "secondary", "action": { "type": "postback", "label": "ถามคำถามอื่น", "data": "intent=ASK_KNOWLEDGE_PROMPT" }}
  ]}
}
```
ให้ปรับสี/ธีมได้ตามที่ทีมออกแบบไว้ (ต้องสวยงามตามวัตถุประสงค์ข้อ 2 ของโครงงาน) แต่โครงสร้างข้อมูล (field ที่โชว์) ต้องครบตามนี้

### 6.7 Knowledge QA
- อ่านคำถามผู้ใช้ → เทียบกับ `faq[].question` และคำสำคัญในหมวด `deductions`, `tax_brackets`, `expense_deduction_by_income_type` ด้วย fuzzy matching
- ถ้าคะแนนความเหมือน ≥ threshold → ตอบด้วย `faq[].answer` หรือประกอบคำตอบจาก field ที่เกี่ยวข้องใน knowledge base
- ถ้าไม่พบคำตอบที่มั่นใจ → ตอบสุภาพว่าไม่แน่ใจ พร้อมแนะนำให้ถามใหม่แบบเจาะจงขึ้น หรือลองปุ่มเมนู (**ห้ามเดาคำตอบหรือสร้างตัวเลขเอง**)

### 6.8 System Log (ตามที่ระบุในข้อเสนอโครงงาน)
ทุกข้อความที่บอทประมวลผล ต้องบันทึกแถวลง SQLite ตาราง `message_log`:

| column | type | คำอธิบาย |
|---|---|---|
| id | INTEGER PK | |
| user_id | TEXT | LINE userId (hash หรือ mask บางส่วนเพื่อความเป็นส่วนตัว) |
| received_at | DATETIME | เวลาที่ webhook รับข้อความ |
| replied_at | DATETIME | เวลาที่ส่ง reply สำเร็จ |
| response_time_ms | INTEGER | replied_at - received_at เป็นมิลลิวินาที |
| intent | TEXT | intent ที่จับได้ |
| success | BOOLEAN | ตอบได้ตาม intent หรือ fallback |

ห้ามบันทึกเนื้อหาข้อความดิบที่มีข้อมูลรายได้/การเงินของผู้ใช้แบบเต็ม (เก็บแค่ metadata พอสำหรับวัด response time และ intent distribution — ตามหลัก data privacy ที่ทีมเคยตกลงไว้)

### 6.9 Error Handling
- ทุก exception ใน handler ต้องถูกจับ (try/except) ไม่ปล่อยให้ FastAPI คืน 500 เปล่าๆ → log error แล้วตอบผู้ใช้ด้วยข้อความสุภาพว่าเกิดข้อผิดพลาด ลองใหม่อีกครั้ง
- Timeout การเรียก LINE Reply API ต้องมี retry 1 ครั้งก่อน log failure

---

## 7. Database Schema (SQLite)

```sql
CREATE TABLE message_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL,
    received_at DATETIME NOT NULL,
    replied_at DATETIME,
    response_time_ms INTEGER,
    intent TEXT,
    success BOOLEAN DEFAULT 1
);

CREATE INDEX idx_message_log_received_at ON message_log(received_at);
```
(ไม่ต้องเก็บเนื้อหาบทสนทนาแบบเต็ม ตามข้อ 6.8)

---

## 8. requirements.txt (เวอร์ชันแนะนำ — ให้ Claude Code ตรวจ/ปรับเป็นเวอร์ชันล่าสุดที่เข้ากันได้ตอน build จริง)

```
fastapi
uvicorn[standard]
line-bot-sdk
rapidfuzz
python-dotenv
sqlalchemy
pytest
httpx
```

---

## 9. Testing Requirements

### 9.1 Unit Tests (pytest) — ต้องมีและต้องผ่านทั้งหมดก่อน deploy
- `test_tax_calculator.py`: ครอบคลุม edge cases ในข้อ 6.5 อย่างน้อย 8 เคส รวมเคสอ้างอิง 8,600 บาท
- `test_intent_router.py`: ทดสอบว่าข้อความตัวอย่างแต่ละ intent ถูกจับถูกต้อง อย่างน้อย intent ละ 3 ตัวอย่าง

### 9.2 Test Cases 20 ข้อ (ตามข้อเสนอโครงงาน)
ให้ Claude Code สร้างไฟล์ `tests/test_cases_20.json` โครงสร้างดังนี้ แล้วเขียนสคริปต์ `scripts/run_test_cases.py` ที่ยิงข้อความเข้า intent router + knowledge QA + calculator โดยตรง (ไม่ต้องผ่าน LINE จริง) แล้วสรุปเปอร์เซ็นต์ถูกต้องออกมาเป็นรายงาน:

```json
[
  {
    "id": 1,
    "category": "knowledge",
    "input": "ภาษีเงินได้บุคคลธรรมดาคืออะไร",
    "expected_intent": "ASK_KNOWLEDGE",
    "expected_answer_contains": "ภาษีที่รัฐจัดเก็บ"
  },
  {
    "id": 2,
    "category": "calculation",
    "input_flow": [
      {"step": "AWAITING_INCOME", "reply": "480000"},
      {"step": "AWAITING_STATUS", "reply": "โสด"},
      {"step": "AWAITING_CHILDREN", "reply": "0"},
      {"step": "AWAITING_OTHER_DEDUCTIONS", "reply": "9000"}
    ],
    "expected_total_tax": 8600
  }
]
```
(ทีมต้องเติมให้ครบ 20 ข้อ โดยแบ่งเป็นความรู้ทั่วไปประมาณ 10 ข้อ และคำนวณ 10 ข้อ ครอบคลุมเคสรายได้หลายระดับ)

### 9.3 Integration Test
- ทดสอบ webhook ด้วย LINE's "Verify" button ใน Developers Console หลัง deploy
- ทดสอบ follow event, message event, postback event อย่างน้อยอย่างละ 1 ครั้งจริงผ่าน LINE app

---

## 10. Deployment Checklist

1. Push โค้ดขึ้น GitHub (private repo)
2. สร้าง Web Service บน Render เชื่อมกับ repo, ตั้งค่า build command `pip install -r requirements.txt`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. ตั้งค่า Environment Variables ในหน้า Render ตามข้อ 5
4. เอา URL ที่ได้ (`https://xxxx.onrender.com/webhook`) ไปตั้งใน LINE Developers Console → Messaging API → Webhook URL → กด Verify
5. รันสคริปต์ `scripts/set_rich_menu.py` เพื่ออัปโหลดและตั้ง default Rich Menu
6. ทดสอบคุยกับบอทจริงผ่าน LINE app ให้ครบทุก intent ก่อนปล่อยให้กลุ่มตัวอย่างใช้งาน

---

## 11. Milestone อ้างอิงตาม Timeline เดิม (7 สัปดาห์)

| สัปดาห์ | งานที่ต้องเสร็จ (อิง requirement ข้อไหน) |
|---|---|
| 1 | ตั้งค่า LINE OA/Channel, โครง repo ตามข้อ 4, ตั้งค่า Render project เปล่าๆ ให้ webhook verify ผ่าน |
| 2 | ออกแบบ Rich Menu (ข้อ 6.2) + Flex Message templates (ข้อ 6.6) |
| 3 | Intent Router (6.3) + Tax Calculator (6.5) + unit tests (9.1) ครบ |
| 4-5 | Conversation flow เต็มรูปแบบ (6.4) + Knowledge QA (6.7) + System Log (6.8) + เปิดให้กลุ่มตัวอย่างทดลองใช้ |
| 6 | รัน Test Cases 20 ข้อ (9.2) + วิเคราะห์ผล response time จาก System Log |
| 7 | แก้บั๊กจากผล Test Cases/feedback + สรุปทำรายงาน |

---

## 12. สิ่งที่อยู่นอกขอบเขต (Out of Scope — ห้าม Claude Code ทำเกินนี้โดยไม่ถาม)

- ไม่ต้องรองรับเงินได้ประเภท 40(2)-40(8) แบบเต็มรูปแบบ (ให้ตอบเป็นความรู้ทั่วไปตามที่ระบุใน knowledge base พอ)
- ไม่ต้องทำระบบ login/สมัครสมาชิกแยก (อิงตัวตนจาก LINE userId พอ)
- ไม่ต้องเชื่อมต่อ LLM API ภายนอกใดๆ ในเวอร์ชันแรก (ถ้าอยากเพิ่มทีหลังให้แยกเป็น optional module ไม่กระทบของเดิม)
- ไม่ต้องทำ payment/ยื่นภาษีจริงผ่านบอท (เป็นเครื่องมือให้ความรู้/คำนวณเบื้องต้นเท่านั้น)

---

## 13. ไฟล์แนบที่ต้องใช้คู่กับ requirement นี้
- `data/tax_knowledge_base.json` — ฐานความรู้ภาษี (มีให้แล้ว วางในโฟลเดอร์ `data/` ตามโครงสร้างข้อ 4 ห้ามแก้ key structure เพราะโค้ดในข้อ 6.5/6.7 อ้างอิง key เหล่านี้ตรงๆ)

---

## คำสั่งเริ่มต้นสำหรับ Claude Code
> อ่านไฟล์นี้ทั้งหมดก่อนเริ่มเขียนโค้ด สร้างโครงสร้างโฟลเดอร์ตามข้อ 4 ก่อน จากนั้นเริ่มจาก Tax Calculator (ข้อ 6.5) พร้อม unit tests ให้ผ่านเคสอ้างอิง 8,600 บาทก่อน แล้วค่อยต่อ Intent Router, Conversation Flow, Flex Message และ webhook ตามลำดับ ถ้าจุดไหนใน spec นี้ขัดแย้งกันเองหรือไม่ชัดเจน ให้หยุดถามก่อนเดาเอง
