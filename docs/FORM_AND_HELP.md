# ฟอร์มกรอกภาษีและผู้ช่วยอธิบาย

## สิ่งที่เปลี่ยน

นำแนวทางแยกหมวดกรอกจาก Streamlit_tax-main.zip มาปรับบน FastAPI เดิม ไม่ต้องติดตั้ง Streamlit หรือเปิดเซิร์ฟเวอร์เพิ่ม ฟอร์มอยู่ที่ `/calculator` และ `/` รองรับมือถือ มีหน้าต่างคำอธิบายและถามต่อโดยไม่ล้างข้อมูล ช่องถามใช้คำค้น หัวข้อ และบริบทที่กำลังกรอก ร่วมกับ RapidFuzz ไม่เรียก LLM API และไม่อ้างว่าสามารถตอบได้ทุกคำถาม

ไม่ได้คัดลอก calculator.py ใน ZIP เพราะตารางในนั้นรวมช่วง 150,001–500,000 เป็น 5% ซึ่งไม่ตรงฐานข้อมูลโครงการ และใช้ขอบล่างแบบลบ 1 บาทในหลายช่วง ใช้เครื่องคำนวณเดิมที่ผ่าน regression tests แทน ส่วน PDF ฟอนต์ และขอบเขตรายได้อื่นใน ZIP ไม่ถูกนำมาเพิ่มในรอบนี้

ฟอร์มใหม่แยกสถานะสมรสจากสิทธิลดหย่อนคู่สมรส รองรับการคำนวณรายได้ของผู้ใช้แยกจากคู่สมรส และแยกจำนวนบุตรสิทธิพื้นฐานกับจำนวนที่มีสิทธิเพิ่ม คำตอบแชต legacy ยังคงสมมติฐานเดิมตาม REQUIREMENTS; หากต้องการระบุเงื่อนไขละเอียดให้ใช้ฟอร์ม

## เปิดใช้งานบน Render

1. Commit และ push โค้ดชุดนี้ขึ้น repository ที่ Render เชื่อมอยู่ แล้วรอ deploy สำเร็จ (ยังไม่ได้ push/deploy ให้อัตโนมัติ)
2. เปิด `https://<โดเมน Render>/calculator` ทดลองตัวอย่าง รายได้ 480,000 / ประกันสังคม 9,000 → ภาษี 8,600 บาท
3. พิมพ์ ‘คำนวณภาษี’ หรือกด Rich Menu เดิม บอทจะส่งการ์ดปุ่ม ‘เปิดฟอร์มคำนวณ’ เพราะ Render กำหนด RENDER_EXTERNAL_URL ให้โดยอัตโนมัติ ไม่ต้องออก access token ใหม่
4. ถ้าใช้โฮสต์อื่น ให้ตั้ง PUBLIC_BASE_URL เป็น HTTPS origin ของบริการ เช่น `https://example.com` (ไม่ใส่ /webhook)
5. Webhook URL เดิมยังเป็น `/webhook` ไม่เปลี่ยนเป็น `/calculator`

หากไม่มี public HTTPS URL การคำนวณในแชตยังใช้ได้ตามเดิม ตัวฟอร์มทดสอบในเครื่องที่ `http://127.0.0.1:8000/calculator` ได้เสมอ

## หน้าต่าง LIFF ภายใน LINE (ตัวเลือกเสริม)

ลิงก์ HTTPS ปกติเปิดฟอร์มในเบราว์เซอร์ได้ทันที แต่ไม่สามารถกำหนดขนาดป็อปอัพ LINE จาก Flex Message ได้ ถ้าต้องการหน้าต่างแบบ Tall:

1. ใน LINE Developers สร้าง/เลือก **LINE Login channel** ใน Provider ที่เหมาะสม (LIFF ไม่ได้เพิ่มในหน้า OA Manager)
2. แท็บ LIFF → Add ตั้งชื่อ LamaTax Calculator, Size **Tall** หรือ Full, Endpoint URL `https://<โดเมน Render>/calculator`
3. เลือก scope ขั้นต่ำที่หน้า Console กำหนด เช่น openid; ฟอร์มไม่อ่าน profile และไม่ส่งข้อความแทนผู้ใช้ ไม่ต้องขอ chat_message.write
4. ตั้ง channel ให้พร้อมใช้งานกับผู้ใช้เป้าหมายตามสถานะและสิทธิ์ของ LINE Login แล้วคัดลอก LIFF ID
5. ตั้ง `LIFF_ID` ใน Render Environment แล้ว redeploy บอทจะใช้ลิงก์ `https://liff.line.me/<LIFF_ID>` อัตโนมัติ
6. ทดสอบบนมือถือ LINE จริง Desktop และ external browser อาจเปิดต่างกัน ปุ่มกลับแชตแสดงเมื่อ SDK ยืนยันว่าอยู่ใน LINE

SDK ใช้สำหรับ init และ closeWindow เท่านั้น ไม่บังคับ login ใน external browser ถ้า SDK โหลดไม่ได้ ฟอร์มยังใช้ได้ ไม่ใส่ channel secret หรือ access token ใน JavaScript

## ความรู้และข้อมูลส่วนตัว

- คำอธิบายแก้ที่ `data/tax_help.json` มี keywords, questions, answer, example, source
- ตัวเลขคำนวณและเพดานประกันยังอ่านจาก `data/tax_knowledge_base.json` อ้างอิงปีภาษี 2568 ไม่ใช่ชุดสิทธิอัปเดตทุกปีอัตโนมัติ
- API `/api/calculate` และ `/api/ask` รับ JSON ผ่าน POST ไม่ส่งรายได้ใน URL ไม่บันทึกข้อความหรือข้อมูลการเงินลง SQLite
- ข้อมูลอยู่ใน DOM ระหว่างเปิดหน้า ไม่ใช้ localStorage/sessionStorage ปิดหรือรีเฟรชหน้าจะไม่เหลือร่าง
- ยอดประกันหักได้ต้องเข้าเงื่อนไขจริง ระบบตรวจเพดานแต่ไม่ได้ตรวจกรมธรรม์/หลักฐาน ยอดอื่นให้กรอกเฉพาะสิทธิที่ตรวจสอบและไม่ซ้ำแล้ว
- ผลเป็นภาษีทั้งปีก่อนหัก ณ ที่จ่าย ไม่ได้ยื่นภาษีหรือคำนวณยอดขอคืน
- Render Free ยังมี cold start และข้อมูล SQLite ไม่ถาวรดังเดิม

## แหล่งอ้างอิง

- LINE LIFF: https://developers.line.biz/en/docs/liff/overview/
- LIFF registration: https://developers.line.biz/en/docs/liff/registering-liff-apps/
- Render external URL: https://render.com/docs/environment-variables
- คู่สมรส: https://www.rd.go.th/60054.html
- สิทธิบุตร: https://www.rd.go.th/61117.html

## ตรวจงาน

`python -m pytest -q` รวม API form, validation, เพดาน, สิทธิครอบครัว, ภาษาพูด และถามคั่นบทสนทนา
ทดสอบในเบราว์เซอร์: กรอก → เปิด ? → ถามต่อ → ปิด → ข้อมูลคงเดิม → คำนวณ → แก้ค่า → ผลเก่าต้องหาย → คำนวณใหม่ รวมการแสดงผลจอมือถือ
