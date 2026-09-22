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


def calculator_url() -> str:
    if LIFF_ID:
        return f"https://liff.line.me/{LIFF_ID}"
    if PUBLIC_BASE_URL.startswith("https://"):
        return PUBLIC_BASE_URL + "/calculator"
    return ""
