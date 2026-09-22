"""Pure tax calculation logic — no LINE / FastAPI dependencies, unit-testable in isolation.

Formulas and bracket table are sourced from data/tax_knowledge_base.json at import time
so the numbers only need to change in one place.
"""
import json
import math
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_BASE_PATH = Path(__file__).resolve().parent.parent / "data" / "tax_knowledge_base.json"

_KB = json.loads(KNOWLEDGE_BASE_PATH.read_text(encoding="utf-8"))
_FAMILY = _KB["deductions"]["personal_and_family"]
PERSONAL_DEDUCTION, SPOUSE_DEDUCTION, FIRST_CHILD_DEDUCTION, NEXT_CHILD_DEDUCTION = (
    item["amount_baht"] for item in _FAMILY[:4]
)
EXPENSE_DEDUCTION_RATE = 0.5
EXPENSE_DEDUCTION_CAP = 100000

VALID_MARITAL_STATUSES = ("single", "married")


@lru_cache(maxsize=1)
def _load_tax_brackets() -> list[dict]:
    return _KB["tax_brackets"]["brackets"]


def calculate_tax(
    annual_income: float,
    marital_status: str,
    children_count: int,
    other_deductions: float,
    *,
    spouse_eligible: bool | None = None,
    additional_children_count: int | None = None,
) -> dict:
    """Calculate personal income tax for a 40(1) salary earner.

    Raises ValueError on invalid input (negative numbers, unknown marital_status) —
    callers (conversation flow) are expected to validate user input before this point.
    """
    if not isinstance(annual_income, (int, float)) or not math.isfinite(annual_income) or annual_income < 0:
        raise ValueError("annual_income must not be negative")
    if type(children_count) is not int or children_count < 0:
        raise ValueError("children_count must not be negative")
    if not isinstance(other_deductions, (int, float)) or not math.isfinite(other_deductions) or other_deductions < 0:
        raise ValueError("other_deductions must not be negative")
    if marital_status not in VALID_MARITAL_STATUSES:
        raise ValueError(f'marital_status must be one of {VALID_MARITAL_STATUSES}')
    if spouse_eligible is not None and type(spouse_eligible) is not bool:
        raise ValueError("spouse_eligible must be boolean")
    if additional_children_count is not None and (
        type(additional_children_count) is not int or not 0 <= additional_children_count <= children_count
    ):
        raise ValueError("additional_children_count must be within eligible children count")

    expense_deduction = min(annual_income * EXPENSE_DEDUCTION_RATE, EXPENSE_DEDUCTION_CAP)

    total_deductions = PERSONAL_DEDUCTION
    if marital_status == "married" and spouse_eligible is not False:
        total_deductions += SPOUSE_DEDUCTION
    if additional_children_count is not None:
        total_deductions += FIRST_CHILD_DEDUCTION * children_count
        total_deductions += (NEXT_CHILD_DEDUCTION - FIRST_CHILD_DEDUCTION) * additional_children_count
    elif children_count >= 1:
        total_deductions += FIRST_CHILD_DEDUCTION
        total_deductions += NEXT_CHILD_DEDUCTION * (children_count - 1)
    total_deductions += other_deductions

    net_income = max(annual_income - expense_deduction - total_deductions, 0)

    tax_by_bracket = []
    total_tax = 0.0
    lower_bound = 0.0

    for bracket in _load_tax_brackets():
        rate = bracket["rate_percent"]
        upper_bound = bracket["max"] if bracket["max"] is not None else float("inf")

        if net_income <= lower_bound:
            lower_bound = upper_bound
            continue

        taxable_in_bracket = min(net_income, upper_bound) - lower_bound
        if taxable_in_bracket > 0 and rate > 0:
            bracket_tax = taxable_in_bracket * rate / 100
            total_tax += bracket_tax
            if upper_bound == float("inf"):
                range_label = f"{int(lower_bound) + 1:,} บาทขึ้นไป"
            else:
                range_label = f"{int(lower_bound) + 1:,}-{int(upper_bound):,}"
            tax_by_bracket.append({
                "range": range_label,
                "rate": rate,
                "tax": bracket_tax,
            })

        lower_bound = upper_bound

    effective_rate_percent = (total_tax / annual_income * 100) if annual_income > 0 else 0.0

    return {
        "gross_income": annual_income,
        "expense_deduction": expense_deduction,
        "total_deductions": total_deductions,
        "net_income": net_income,
        "tax_by_bracket": tax_by_bracket,
        "total_tax": total_tax,
        "effective_rate_percent": effective_rate_percent,
    }
