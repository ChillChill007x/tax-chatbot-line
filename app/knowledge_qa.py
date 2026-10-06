"""Shared knowledge access and backwards-compatible answer interface."""
import json
from functools import lru_cache
from pathlib import Path

KNOWLEDGE_BASE_PATH = Path(__file__).resolve().parent.parent / "data" / "tax_knowledge_base.json"


@lru_cache(maxsize=1)
def _load_knowledge_base() -> dict:
    return json.loads(KNOWLEDGE_BASE_PATH.read_text(encoding="utf-8"))


def answer_details(text: str, context: str | None = None, history=None) -> dict:
    from app.ai_answers import answer
    return answer(text, context, history)


def answer_question(text: str) -> tuple[str, bool]:
    result = answer_details(text)
    return result["answer"], result["confident"]
