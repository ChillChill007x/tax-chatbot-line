"""Per-userId conversation state machine for the multi-turn tax calculation flow.

In-memory dict keyed by LINE userId, with a TTL so abandoned flows don't leak
memory (REQUIREMENTS.md 6.4). Not persisted — losing state on process restart
is acceptable for this scope (values are re-collected from the user).
"""
import time
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from typing import Optional

STATE_TTL_SECONDS = 15 * 60


class ConversationStep(str, Enum):
    IDLE = "IDLE"
    AWAITING_YEAR = "AWAITING_YEAR"
    AWAITING_INCOME = "AWAITING_INCOME"
    AWAITING_STATUS = "AWAITING_STATUS"
    AWAITING_CHILDREN = "AWAITING_CHILDREN"
    AWAITING_OTHER_DEDUCTIONS = "AWAITING_OTHER_DEDUCTIONS"


@dataclass
class ConversationState:
    step: ConversationStep = ConversationStep.IDLE
    tax_year: str = "2568"
    income: Optional[float] = None
    marital_status: Optional[str] = None
    children_count: Optional[int] = None
    other_deductions: Optional[float] = None
    last_topic: Optional[str] = None
    history: list[dict] = field(default_factory=list)
    updated_at: float = field(default_factory=time.time)


class ConversationStateManager:
    def __init__(self) -> None:
        self._states: dict[str, ConversationState] = {}
        self._lock = Lock()

    def get(self, user_id: str) -> ConversationState:
        with self._lock:
            for key in list(self._states):
                if self._is_expired(self._states[key]):
                    del self._states[key]
            state = self._states.get(user_id)
            if state is None or self._is_expired(state):
                state = ConversationState()
            state.updated_at = time.time()
            return state

    def set(self, user_id: str, state: ConversationState) -> None:
        state.updated_at = time.time()
        with self._lock:
            self._states[user_id] = state

    def reset(self, user_id: str) -> None:
        with self._lock:
            self._states.pop(user_id, None)

    def _is_expired(self, state: ConversationState) -> bool:
        return (time.time() - state.updated_at) > STATE_TTL_SECONDS


state_manager = ConversationStateManager()
