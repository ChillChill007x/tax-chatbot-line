"""Check /models using the first configured key; never print credentials/errors."""
import httpx
from app import config


def main():
    if not config.AI_KEYS:
        print("Missing KKU_API_KEYS in server environment/.env")
        return 1
    if not config.AI_BASE_URL.startswith("https://"):
        print("AI_BASE_URL must use HTTPS")
        return 1
    try:
        response = httpx.get(config.AI_BASE_URL + "/models",
                            headers={"Authorization": "Bearer " + config.AI_KEYS[0]},
                            timeout=15, follow_redirects=False)
        if response.status_code != 200:
            print("KKU /models HTTP status:", response.status_code)
            return 1
        for row in response.json()["data"]:
            print("id:", row.get("id"), "owned_by:", row.get("owned_by"))
        print("Confirm the chat model name with KKU Models documentation before enabling AI.")
        return 0
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        print("Could not read KKU model list. Check connectivity and configuration.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
