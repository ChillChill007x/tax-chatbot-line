"""Stateless calculator and contextual help API; financial inputs are not stored."""
from pathlib import Path
from typing import Literal
from fastapi import APIRouter
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app import config, help_topics, knowledge_qa
from app.tax_calculator import calculate_tax
from app.tax_years import YEARS, validate_scope, limited_answer

router = APIRouter()
STATIC = Path(__file__).resolve().parent / "static"


class CalculationInput(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tax_year: Literal["2568", "2569"] = "2568"
    income: float = Field(ge=0, le=1_000_000_000)
    income_period: Literal["annual", "monthly"] = "annual"
    bonus: float = Field(default=0, ge=0, le=1_000_000_000)
    marital_status: Literal["single", "married"] = "single"
    spouse_eligible: bool = Field(default=False, strict=True)
    children_count: int = Field(default=0, ge=0, le=30, strict=True)
    additional_children_count: int = Field(default=0, ge=0, le=30, strict=True)
    social_security: float = Field(default=0, ge=0, le=1_000_000_000)
    life_insurance: float = Field(default=0, ge=0, le=1_000_000_000)
    health_insurance: float = Field(default=0, ge=0, le=1_000_000_000)
    other_deductions: float = Field(default=0, ge=0, le=1_000_000_000)
    donation_double: float = Field(default=0, ge=0, le=1_000_000_000)
    donation_general: float = Field(default=0, ge=0, le=1_000_000_000)

    @model_validator(mode="after")
    def check_family(self):
        validate_scope(self.tax_year, self.other_deductions, self.donation_double, self.donation_general)
        if self.additional_children_count > self.children_count:
            raise ValueError("จำนวนบุตรสิทธิเพิ่มต้องไม่เกินจำนวนบุตรที่ใช้สิทธิทั้งหมด")
        if self.spouse_eligible and self.marital_status != "married":
            raise ValueError("สิทธิคู่สมรสใช้ได้เฉพาะสถานะสมรส")
        return self


class HistoryMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)


class QuestionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tax_year: Literal["2568", "2569"] = "2568"
    question: str = Field(min_length=1, max_length=800)
    context: str | None = Field(default=None, max_length=40)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=6)


@router.get("/calculator", include_in_schema=False)
@router.get("/", include_in_schema=False)
def calculator_page():
    return FileResponse(STATIC / "calculator.html", headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/api/form-config")
def form_config():
    kb = knowledge_qa._load_knowledge_base()
    return {"tax_year": "2568", "tax_years": YEARS, "liff_id": config.LIFF_ID,
            "ai_enabled": config.AI_ENABLED and bool(config.AI_KEYS),
            "topics": {key: {"title": value["title"], "answer": help_topics.explain(key), "source": value["source"]}
                       for key, value in help_topics.topics().items()},
            "disclaimer": kb["meta"]["disclaimer"]}


@router.post("/api/calculate")
def calculate(data: CalculationInput):
    kb = knowledge_qa._load_knowledge_base()
    insurance = {row["name"]: row["amount_baht"] for row in kb["deductions"]["insurance_and_investment"]}
    social = min(data.social_security, YEARS[data.tax_year]["social_security_cap"])
    life = min(data.life_insurance, insurance["เบี้ยประกันชีวิต (ตนเอง)"])
    health = min(data.health_insurance, insurance["เบี้ยประกันสุขภาพ (ตนเอง)"], max(0, insurance["เบี้ยประกันชีวิต (ตนเอง)"] - life))
    income = data.income * (12 if data.income_period == "monthly" else 1) + data.bonus
    result = calculate_tax(income, data.marital_status, data.children_count,
                           social + life + health + data.other_deductions,
                           spouse_eligible=data.spouse_eligible,
                           additional_children_count=data.additional_children_count,
                           donation_double=data.donation_double, donation_general=data.donation_general,
                           tax_year=data.tax_year)
    notes = [YEARS[data.tax_year]["notice"]] if data.tax_year == "2569" else []
    for key, label in [("double", "สิทธิบริจาคหลังคูณ 2"), ("general", "เงินบริจาคทั่วไป")]:
        item = result["donations"][key]
        if item["excess"] > 0:
            notes.append(f"{label}: ใช้สิทธิได้ {item['allowed']:,.2f} บาท ส่วนที่เกินเพดาน {item['excess']:,.2f} บาทไม่นำมาหักเพิ่ม")
    for label, entered, allowed in [("ประกันสังคม", data.social_security, social),
                                    ("ประกันชีวิต", data.life_insurance, life),
                                    ("ประกันสุขภาพ", data.health_insurance, health)]:
        if entered > allowed:
            notes.append(f"{label}: ใช้สิทธิ {allowed:,.2f} บาท ตามเพดานปีภาษี {data.tax_year} และเพดานรวม")
    return {**result, "tax_year": data.tax_year, "notes": notes,
            "applied_deductions": {"social_security": social, "life_insurance": life, "health_insurance": health, "other": data.other_deductions}}


@router.post("/api/ask")
def ask(data: QuestionInput):
    if data.tax_year == "2569":
        return limited_answer(data.tax_year)
    return knowledge_qa.answer_details(data.question, data.context, [m.model_dump() for m in data.history])
