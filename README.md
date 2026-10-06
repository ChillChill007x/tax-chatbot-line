# ผู้ช่วยภาษีบน LINE

รองรับ AI เสริมผ่าน KKU IntelSphere (เปิดใช้เป็นทางเลือก): ดู [คู่มือตั้งค่า KKU AI](docs/KKU_AI.md)
ค่าเริ่มต้นยังปิด AI; เมื่อเปิด คำถามและประวัติย่อจะถูกส่งไป KKU เพื่อเรียบเรียงคำตอบจากฐานความรู้

FastAPI + LINE SDK v3 + SQLite + RapidFuzz; โหมด local ไม่ใช้ LLM API ส่วนโหมด KKU ใช้โควตาโมเดลต่อคำขอ
รองรับความรู้ภาษี เมนูลดหย่อน และบทสนทนาคำนวณเงินเดือน 40(1)

ใหม่: ฟอร์มมือถือ `/calculator` พร้อมปุ่ม ? และถามคำอธิบายระหว่างกรอก เปิดจากปุ่มคำนวณใน LINE ได้หลัง deploy บน Render อ่านวิธีเปิดใช้และตั้ง LIFF แบบ Tall ใน [คู่มือฟอร์มและผู้ช่วย](docs/FORM_AND_HELP.md)

ระบบตอบคำถามใช้การค้นความรู้แบบ local (BM25 + จัดอันดับคำถาม/ชื่อสิทธิ) พร้อมบริบท หัวข้ออ้างอิง และถามกลับเมื่อกำกวม ไม่มีค่า LLM API อ่านรายละเอียดและข้อจำกัดใน [คู่มือ retrieval](docs/RETRIEVAL.md)

## รันในเครื่อง

ใช้ Python 3.11+ จากโฟลเดอร์โครงการ:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
# ใส่ LINE_CHANNEL_ACCESS_TOKEN และ LINE_CHANNEL_SECRET ใน .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

ตรวจสถานะที่ http://127.0.0.1:8000/health และ API docs ที่ /docs
ถ้าไม่มี LINE credentials ยังทดสอบ offline ได้ แต่ webhook จะปฏิเสธลายเซ็น
ห้ามส่ง token/secret ขึ้น GitHub หรือใส่ในภาพหน้าจอ

## ทดสอบ

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m scripts.run_test_cases
.\.venv\Scripts\python.exe -m scripts.build_assets
```

Acceptance มีความรู้ 10 ข้อ + บทสนทนาคำนวณ 10 กรณี ผ่าน handlers จริงและตรวจยอดใน Flex
ตัวอย่าง 480,000 บาท โสด ไม่มีบุตร ลดหย่อนอื่น 9,000 บาท ต้องได้ภาษี 8,600 บาท
Unit/integration tests ครอบคลุม validation, TTL, ยกเลิก, ลายเซ็น, follow/message/postback และ privacy log
การทดสอบ LINE API ใช้ mock จึงยังต้องทดสอบบน LINE จริงหลัง deploy
ผลตรวจในเครื่องวันที่ 22 กันยายน 2569: pytest ผ่าน 82 ข้อ, acceptance 20/20, pip check ผ่าน
มี deprecation warning จาก Starlette/httpx/anyio 2 รายการ แต่ไม่มี test failure

## ฐานข้อมูลภาษีและขอบเขต

- ฐานความรู้เดิมอ้างอิงปีภาษี 2568 ไม่ใช่ข้อมูลอัปเดตครบทุกสิทธิของปี 2569
- คง key structure เดิมไว้ และแก้คำอธิบายเกณฑ์ยื่นแบบให้แยกเงินเดือนอย่างเดียวตาม https://www.rd.go.th/551.html (ตรวจ 22 กันยายน 2569)
- สูตรสมรสใน REQUIREMENTS สมมติว่ามีสิทธิลดหย่อนคู่สมรส และบุตรคนที่ 2 เป็นต้นไปสมมติว่าเข้าเงื่อนไขสิทธิเพิ่ม สูตรนี้ไม่ครอบคลุมทุกครอบครัว จึงแจ้งข้อสมมติก่อนรับข้อมูล
- ผลลัพธ์เป็นภาษีเบื้องต้นก่อนหักภาษี ณ ที่จ่าย ไม่ใช่ยอดชำระเพิ่มหรือขอคืน
- อัตราภาษีและค่าลดหย่อนครอบครัวอ่านจาก JSON; อัตราค่าใช้จ่ายเงินเดือน 50% เพดาน 100,000 บาทอยู่ใน calculator เพราะฐานความรู้ส่วนนี้เป็นข้อความ ไม่ใช่ฟิลด์ตัวเลข
- แก้ชุดทดสอบเดิม: รายได้ 310,000 (ไม่ใช่ 210,000) จึงเหลือเงินได้สุทธิ 150,000 เมื่อไม่มีลดหย่อนอื่น

## Deploy Render และ LINE

1. สร้าง private repository และ push โครงการ (โฟลเดอร์นี้ยังไม่ได้ init Git)
2. สร้าง Render Blueprint จาก `render.yaml` และใส่ LINE secrets ใน Dashboard
3. Blueprint ใช้ Free ไม่มี persistent disk และ DATABASE_URL เป็น `sqlite:///./data/app.db` ข้อมูล SQLite จะหายเมื่อพัก/restart/deploy และ cold start กระทบเวลาเฉลี่ย 2 วินาที จึงเหมาะสำหรับทดลอง หากต้องเก็บ log ระยะยาวต้องเปลี่ยนแผนจัดเก็บข้อมูลก่อน
4. ตั้ง webhook URL เป็น `https://<service>.onrender.com/webhook` แล้ว Verify ใน LINE Developers Console
5. เปิด Use webhook และปรับข้อความตอบอัตโนมัติของ OA เพื่อไม่ให้ตอบซ้ำ
6. ตรวจ `assets/rich_menu.png` แล้วรัน `python -m scripts.set_rich_menu` เพื่ออัปโหลดและตั้ง default menu จริง
7. ทดสอบเพิ่มเพื่อน พิมพ์ถาม กดเมนู คำนวณ ยกเลิก และหมดอายุบทสนทนาบน LINE จริง

รัน **worker เดียว / instance เดียว** เพราะ conversation state อยู่ในหน่วยความจำและหมดอายุ 15 นาที
Webhook ตรวจ signature ก่อนส่งงานไป threadpool; metadata log นับเวลาตั้งแต่รับ webhook ถึง reply สำเร็จ
Background tasks ไม่ใช่ durable queue: งานที่รับแล้วอาจหายหาก process หยุดกลางทาง และ state หายเมื่อ restart
ยังไม่ได้ทำ persistent event deduplication จึงควรปิด Webhook redelivery จนกว่าจะเพิ่มการกันประมวลผล event ซ้ำ
LINE call มี timeout และ retry หนึ่งครั้ง; retry reply token ที่ถูกใช้แล้วอาจถูก LINE ปฏิเสธ
ยังไม่ได้วัด uptime 2 สัปดาห์ ความพึงพอใจ หรือ response time บนระบบจริง

## ออกแบบเมนูและ Flex

`assets/rich_menu.png` ขนาด 2500×1686 แบ่ง 4 ช่องตรงกับ 4 ฟังก์ชัน แต่ละช่องใช้ postback
สร้างด้วยสคริปต์วาดภาพที่แก้ไขได้ โดยใช้ฟอนต์ Tahoma ที่ติดตั้งใน Windows
`assets/flex_preview/*.json` นำเข้า LINE Flex Message Simulator เพื่อดู layout จริงก่อนเผยแพร่
SDK validation ไม่แทนการตรวจ rendering บนมือถือจริง

## วัดผลจาก metadata

```powershell
python -m scripts.report_metrics
```

ไม่มีข้อความดิบหรือรายได้ในตาราง message_log; userId เก็บเป็น SHA-256 ตัดเหลือ 16 ตัว
success หมายถึงตอบสำเร็จและไม่ fallback ไม่ได้ยืนยันความถูกต้องทางภาษี
