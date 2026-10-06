"""Environment variable loading."""
import os

from dotenv import load_dotenv

load_dotenv()

LINE_CHANNEL_ACCESS_TOKEN = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_CHANNEL_SECRET = os.getenv("LINE_CHANNEL_SECRET", "")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/app.db")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
PORT = int(os.getenv("PORT", "8000"))
PUBLIC_BASE_URL = (os.getenv("PUBLIC_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
LIFF_ID = os.getenv("LIFF_ID", "").strip()

# KKU IntelSphere credentials stay on the server. No credentials are logged.
AI_ENABLED = os.getenv("AI_ENABLED", "false").lower() == "true"
AI_BASE_URL = os.getenv("AI_BASE_URL", "https://gen.ai.kku.ac.th/api/v1").rstrip("/")
AI_MODEL = os.getenv("AI_MODEL", "deepseek-pro")
AI_KEYS = tuple(dict.fromkeys(k.strip() for k in os.getenv("KKU_API_KEYS", "").split(",") if k.strip()))
AI_DAILY_TOKENS = int(os.getenv("AI_DAILY_TOKENS_PER_KEY", "1000000"))
AI_MAX_OUTPUT = int(os.getenv("AI_MAX_OUTPUT_TOKENS", "700"))
AI_TIMEOUT = float(os.getenv("AI_TIMEOUT_SECONDS", "15"))
# Local budgeting boundary only; KKU remains authoritative about quota resets.
AI_QUOTA_UTC_OFFSET = int(os.getenv("AI_QUOTA_UTC_OFFSET", "7"))


def calculator_url() -> str:
    if LIFF_ID:
        return f"https://liff.line.me/{LIFF_ID}"
    if PUBLIC_BASE_URL.startswith("https://"):
        return PUBLIC_BASE_URL + "/calculator"
    return ""
