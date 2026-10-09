"use strict";
const $ = (id) => document.getElementById(id);
const form = $("tax-form"), dialog = $("help-dialog");
let formConfig = null, context = null, result = null, calculateVersion = 0, questionVersion = 0;
const money = (n) => new Intl.NumberFormat("th-TH", {maximumFractionDigits: 2}).format(n);
const numericFields = ["income", "bonus", "children_count", "additional_children_count", "social_security", "life_insurance", "health_insurance", "other_deductions", "donation_double", "donation_general"];
let donationVersion = 0, donationTimer;
let aiHistory = [];
function inputData() {
  const data = Object.fromEntries(numericFields.map(key => [key, Number($(key).value)]));
  return {...data, tax_year: $("tax_year").value, income_period: form.elements.income_period.value, marital_status: $("marital_status").value, spouse_eligible: $("spouse_eligible").checked};
}
function donationHints(donations) {
  for (const key of ["double", "general"]) {
    const item = donations[key];
    $(key + "-cap").textContent = `ใช้สิทธิได้ ${money(item.allowed)} บาท · เพดาน ${money(item.cap)} บาท`;
    $(key + "-excess").textContent = item.excess > 0 ? `${key === "double" ? "ยอดสิทธิหลังคูณ 2" : "ยอดบริจาค"}เกินเพดาน ${money(item.excess)} บาท` : "";
  }
  $("donation-status").textContent = `ฐานก่อนเงินบริจาค ${money(donations.base)} บาท หลังหักค่าใช้จ่ายและค่าลดหย่อนอื่นแล้ว`;
}
function scheduleDonationPreview() {
  clearTimeout(donationTimer); const version = ++donationVersion;
  for (const key of ["double", "general"]) { $(key + "-cap").textContent = "กรอกข้อมูลให้ครบเพื่อดูเพดานของคุณ"; $(key + "-excess").textContent = ""; }
  $("donation-status").textContent = "เพดานจะอัปเดตตามรายได้และสิทธิที่กรอก";
  if ([...form.elements].some(el => el.validity && !el.validity.valid) || Number($("additional_children_count").value) > Number($("children_count").value)) return;
  $("donation-status").textContent = "กำลังตรวจเพดานเงินบริจาค…";
  donationTimer = setTimeout(async () => {
    try { const data = await api("/api/calculate", inputData()); if (version === donationVersion) donationHints(data.donations); }
    catch { if (version === donationVersion) $("donation-status").textContent = "ยังตรวจเพดานไม่ได้ กดดูผลคำนวณเพื่อลองอีกครั้ง ข้อมูลที่กรอกยังอยู่"; }
  }, 450);
}
function message(text) { $("page-message").textContent = text; $("page-message").hidden = !text; }
async function api(path, data) {
  const controller = new AbortController(), timeout = setTimeout(() => controller.abort(), 25000);
  try {
    const response = await fetch(path, {method: data ? "POST" : "GET", headers: data ? {"Content-Type": "application/json"} : {}, body: data ? JSON.stringify(data) : undefined, signal: controller.signal, cache: "no-store"});
    if (!response.ok) {
      if (response.status === 422 && data?.tax_year === "2569") throw new Error("ปี 2569 รองรับสิทธิพื้นฐานเท่านั้น ตรวจจำนวนเงินและเว้นค่าลดหย่อนอื่น/บริจาค");
      if (response.status === 422) throw new Error("ตรวจจำนวนเงินและจำนวนบุตรอีกครั้ง บุตรสิทธิเพิ่มต้องไม่เกินบุตรทั้งหมด");
      throw new Error("เชื่อมต่อผู้ช่วยไม่สำเร็จ ลองอีกครั้ง ข้อมูลที่กรอกยังอยู่");
    }
    return await response.json();
  } catch (error) {
    if (error.name === "AbortError") throw new Error("เซิร์ฟเวอร์กำลังใช้เวลาตอบ ลองอีกครั้งในสักครู่ ข้อมูลที่กรอกยังอยู่");
    throw error;
  } finally { clearTimeout(timeout); }
}
function showDialog() { if (!dialog.open) dialog.showModal(); }
function clearTopic() { $("topic-content").hidden = true; $("help-title").textContent = "ถามได้ ไม่ต้องเริ่มกรอกใหม่"; }
function showTopic(topic) {
  questionVersion++;
  context = topic;
  aiHistory = [];
  $("chat-history").replaceChildren();
  if ($("tax_year").value === "2569") { clearTopic(); showDialog(); ask("อธิบาย " + topic); return; }
  const item = formConfig?.topics[topic];
  if (!item) { clearTopic(); showDialog(); message("ยังโหลดคำอธิบายไม่สำเร็จ ลองพิมพ์คำถามในช่องผู้ช่วยได้เลย"); return; }
  $("help-title").textContent = item.title;
  $("topic-answer").textContent = item.answer;
  $("topic-source").href = item.source;
  $("topic-content").hidden = false;
  $("question-label").textContent = "ถามต่อเกี่ยวกับหัวข้อนี้ หรือถามเรื่องอื่นได้";
  showDialog(); $("help-scroll").scrollTop = 0;
}
function appendChat(text, role, source) {
  const entry = document.createElement("div"); entry.className = "chat-entry " + role; entry.textContent = text;
  if (source && source.startsWith("https://www.rd.go.th/")) { const link = document.createElement("a"); link.href = source; link.textContent = "อ่านจากกรมสรรพากร ↗"; link.target = "_blank"; link.rel = "noopener noreferrer"; entry.append(link); }
  $("chat-history").append(entry); $("help-scroll").scrollTop = $("help-scroll").scrollHeight;
}
async function ask(question) {
  const version = ++questionVersion;
  $("ask-button").disabled = true; appendChat(question, "user");
  try { const answer = await api("/api/ask", {question, context, history: aiHistory, tax_year: $("tax_year").value}); if (version !== questionVersion) return;
    aiHistory = [...aiHistory, {role: "user", content: question.slice(0, 800)}, {role: "assistant", content: answer.answer.slice(0, 1200)}].slice(-6);
    appendChat(answer.answer, "assistant", answer.source); context = answer.topic;
    const entry = $("chat-history").lastElementChild;
    if (answer.sources?.length) {
      const note = document.createElement("small");
      note.textContent = "อ้างอิงฐานข้อมูลปี " + answer.tax_year + ": " + answer.sources.map(source => source.title).join(" / ");
      entry.append(note);
    }
    if (answer.suggestions?.length) {
      const choices = document.createElement("div"); choices.className = "suggestions";
      for (const title of answer.suggestions) { const button = document.createElement("button"); button.type = "button"; button.textContent = title; button.dataset.suggest = title; choices.append(button); }
      entry.append(choices);
    }
    $("help-scroll").scrollTop = $("help-scroll").scrollHeight;
  } catch (error) { if (version === questionVersion) appendChat(error.message, "assistant"); }
  finally { $("ask-button").disabled = false; }
}
document.addEventListener("click", (event) => {
  const suggestion = event.target.closest("[data-suggest]");
  if (suggestion) { ask(suggestion.dataset.suggest); return; }
  const help = event.target.closest("[data-topic], [data-question]"); if (!help) return;
  if (help.dataset.topic) showTopic(help.dataset.topic);
  else { aiHistory = []; context = null; clearTopic(); $("chat-history").replaceChildren(); showDialog(); ask(help.dataset.question); }
});
$("help-close").onclick = () => dialog.close();
for (const id of ["ask-open", "ask-floating"]) $(id).onclick = () => { if (context && formConfig?.topics[context]) showTopic(context); else {clearTopic(); showDialog();} };
$("question-form").onsubmit = (event) => {event.preventDefault(); const q = $("question").value.trim(); if (q) {$("question").value = ""; ask(q);} };
form.addEventListener("focusin", (event) => { if (event.target.dataset.context) context = event.target.dataset.context; });
function invalidate() { calculateVersion++; result = null; $("result").hidden = true; $("result-empty").hidden = false; $("result-title").textContent = "พร้อมเมื่อคุณพร้อม"; $("copy-status").textContent = ""; }
function updateFields() {
  const year = $("tax_year").value;
  $("year-badge").textContent = "ปีภาษี " + year;
  $("year-notice").textContent = formConfig?.tax_years[year]?.notice || (year === "2569" ? "ปี 2569: ประมาณการเงินเดือนเฉพาะสิทธิพื้นฐาน ยังไม่รวมค่าลดหย่อนอื่นและเงินบริจาค" : "รายได้ปี 2568 ยื่นในปี 2569");
  $("social-year-hint").textContent = `ประกันสังคม ม.33: กรอกยอดจ่ายจริง เพดานทั่วไป ${year === "2569" ? "10,500" : "9,000"} บาท/ปี`;
  for (const id of ["other_deductions", "donation_double", "donation_general"]) { $(id).disabled = year === "2569"; if ($(id).disabled) $(id).value = "0"; }

  const married = $("marital_status").value === "married"; $("spouse-section").hidden = !married;
  if (!married) $("spouse_eligible").checked = false;
  const monthly = form.elements.income_period.value === "monthly";
  $("income-label").textContent = monthly ? "เงินเดือนต่อเดือน" : "เงินเดือน / ค่าจ้างรวมทั้งปี";
  $("income-hint").textContent = monthly ? "ใช้เมื่อได้เงินเดือนเท่ากันครบ 12 เดือน หากไม่ครบปีให้กรอกยอดทั้งปี" : `รวมยอดของปีภาษี ${year} ไม่รวมโบนัสที่กรอกด้านข้าง`;
}
$("tax_year").addEventListener("change", () => { questionVersion++; aiHistory = []; context = null; $("chat-history").replaceChildren(); clearTopic(); invalidate(); updateFields(); scheduleDonationPreview(); });
form.addEventListener("input", () => { invalidate(); updateFields(); scheduleDonationPreview(); });
form.addEventListener("invalid", (event) => { const details = event.target.closest("details"); if(details) details.open = true; }, true);
form.addEventListener("reset", () => {invalidate(); questionVersion++; aiHistory = []; donationVersion++; clearTimeout(donationTimer); $("form-error").hidden = true; message(""); $("chat-history").replaceChildren(); context = null; form.querySelectorAll("details").forEach(el => el.open = false); setTimeout(() => {updateFields(); scheduleDonationPreview();}, 0); });
$("sample").onclick = () => {form.reset(); $("income").value = "480000"; $("social_security").value = "9000"; message("กำลังใช้ข้อมูลตัวอย่าง: รายได้ 480,000 บาท โสด ไม่มีบุตร ประกันสังคม 9,000 บาท กดดูผลเพื่อทดลอง"); updateFields(); };
function renderResult(data) {
  donationHints(data.donations);
  $("result-title").textContent = "ประมาณการปีภาษี " + data.tax_year; $("result-empty").hidden = true; $("result").hidden = false;
  $("total-tax").textContent = money(data.total_tax); $("result-lines").replaceChildren();
  const rows = [["รายได้ทั้งปี", money(data.gross_income) + " บาท"], ["หักค่าใช้จ่าย", money(data.expense_deduction) + " บาท"], ["หักค่าลดหย่อน", money(data.total_deductions) + " บาท"], ["เงินได้สุทธิ", money(data.net_income) + " บาท"], ["อัตราภาษีเฉลี่ย", data.effective_rate_percent.toFixed(2) + "%"]];
  if (data.donations.double.paid || data.donations.general.paid) rows.splice(3, 0,
    ["ในนี้เป็นสิทธิบริจาค 2 เท่า", money(data.donations.double.allowed) + " บาท"],
    ["ในนี้เป็นบริจาคทั่วไป", money(data.donations.general.allowed) + " บาท"]);
  for (const [label, value] of rows) {const row = document.createElement("div"), dt = document.createElement("dt"), dd = document.createElement("dd"); row.className = "result-row"; dt.textContent = label; dd.textContent = value; row.append(dt,dd); $("result-lines").append(row);}
  $("bracket-lines").replaceChildren();
  for (const bracket of data.tax_by_bracket) {const row = document.createElement("div"), label = document.createElement("span"), value = document.createElement("span"); row.className = "bracket"; label.textContent = bracket.range + " (" + bracket.rate + "%)"; value.textContent = money(bracket.tax) + " บาท"; row.append(label,value); $("bracket-lines").append(row);}
  if (!data.tax_by_bracket.length) $("bracket-lines").textContent = "เงินได้สุทธิอยู่ในช่วงยกเว้นภาษี";
  $("result-notes").replaceChildren(); for (const note of data.notes) {const li = document.createElement("li"); li.textContent = note; $("result-notes").append(li);}
  if (window.matchMedia("(max-width:780px)").matches) $("result-title").scrollIntoView({behavior: "smooth", block:"start"});
}
form.onsubmit = async (event) => {
  event.preventDefault(); $("form-error").hidden = true; const data = {};
  for (const key of numericFields) data[key] = Number($(key).value);
  data.tax_year = $("tax_year").value; data.income_period = form.elements.income_period.value; data.marital_status = $("marital_status").value; data.spouse_eligible = $("spouse_eligible").checked;
  if (data.additional_children_count > data.children_count) {$("form-error").textContent = "จำนวนบุตรที่มีสิทธิเพิ่มต้องไม่มากกว่าจำนวนบุตรทั้งหมด"; $("form-error").hidden = false; return;}
  const version = ++calculateVersion; $("calculate-button").disabled = true; $("calculate-button").textContent = "กำลังคำนวณ…";
  try {const response = await api("/api/calculate", data); if(version !== calculateVersion) return; result = response; renderResult(result);}
  catch(error) {if(version === calculateVersion) {$("form-error").textContent = error.message; $("form-error").hidden = false;}}
  finally {$("calculate-button").disabled = false; $("calculate-button").textContent = "ดูผลคำนวณภาษี →";}
};
$("copy-result").onclick = async () => { if(!result) return; const text = `LamaTax • ปีภาษี ${result.tax_year}\nรายได้ ${money(result.gross_income)} บาท\nเงินได้สุทธิ ${money(result.net_income)} บาท\nภาษีประมาณ ${money(result.total_tax)} บาท (ก่อนหัก ณ ที่จ่าย)\nเป็นการประมาณจากข้อมูลที่กรอก ไม่ใช่การยื่นภาษี\n${result.notes.join("\n")}`;
  try {await navigator.clipboard.writeText(text); $("copy-status").textContent = "คัดลอกแล้ว นำไปวางในแชตได้เลย";} catch {$("copy-status").textContent = "เบราว์เซอร์นี้ไม่อนุญาตให้คัดลอก กรุณาจับภาพหน้าจอแทน";}
};
async function setupLiff(id) {
  if (!id) return;
  try {await new Promise((resolve,reject) => {const script = document.createElement("script");script.src="https://static.line-scdn.net/liff/edge/2/sdk.js";script.onload=resolve;script.onerror=reject;document.head.append(script);});
    await window.liff.init({liffId:id}); if(window.liff.isInClient()) {$("close-line").hidden=false;$("close-line").onclick=()=>window.liff.closeWindow();}
  } catch {message("ใช้ฟอร์มต่อได้ตามปกติ แต่ยังเชื่อมหน้าต่าง LINE ไม่สำเร็จ");}
}
api("/api/form-config").then(data => {formConfig=data;updateFields();if(data.ai_enabled) document.querySelector(".privacy-note").textContent = "เมื่อถามผู้ช่วย คำถามและประวัติสนทนาสั้น ๆ จะส่งไป KKU IntelSphere เพื่อช่วยตอบ กรุณาไม่พิมพ์เลขบัตรประชาชนหรือข้อมูลลับ ระบบคำนวณใช้สูตรของเว็บไซต์";setupLiff(data.liff_id);}).catch(()=>message("ยังโหลดคำอธิบายไม่ได้ ลองรีเฟรชก่อนกรอก หรือพิมพ์ถามผู้ช่วยได้"));
