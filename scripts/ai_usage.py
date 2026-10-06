"""Run locally: python -m scripts.ai_usage. No keys or user messages printed."""
import json
from app.ai_client import usage_summary

if __name__ == "__main__":
    print(json.dumps(usage_summary(), indent=2))
