"""Upload a reviewed image and set the default menu. Explicit CLI execution only."""
from pathlib import Path
import httpx
from app.config import LINE_CHANNEL_ACCESS_TOKEN

BUTTONS = [
    ("คำนวณภาษี", "CALCULATE_TAX_START"),
    ("ถามคำถามภาษี", "ASK_KNOWLEDGE_PROMPT"),
    ("ค่าลดหย่อนมีอะไรบ้าง", "ASK_DEDUCTION_LIST"),
    ("เกี่ยวกับเรา", "ABOUT"),
]


def main():
    if not LINE_CHANNEL_ACCESS_TOKEN:
        raise SystemExit("Set LINE_CHANNEL_ACCESS_TOKEN in .env first")
    image = Path("assets/rich_menu.png").read_bytes()
    menu = {"size": {"width": 2500, "height": 1686}, "selected": True,
            "name": "Tax Assistant", "chatBarText": "เมนูผู้ช่วยภาษี", "areas": []}
    for i, (label, intent) in enumerate(BUTTONS):
        menu["areas"].append({"bounds": {"x": (i % 2) * 1250, "y": (i // 2) * 843,
                             "width": 1250, "height": 843},
                             "action": {"type": "postback", "label": label, "data": f"intent={intent}"}})
    with httpx.Client(headers={"Authorization": f"Bearer {LINE_CHANNEL_ACCESS_TOKEN}"}, timeout=20) as client:
        response = client.post("https://api.line.me/v2/bot/richmenu", json=menu)
        response.raise_for_status()
        menu_id = response.json()["richMenuId"]
        try:
            response = client.post(f"https://api-data.line.me/v2/bot/richmenu/{menu_id}/content",
                                   content=image, headers={"Content-Type": "image/png"})
            response.raise_for_status()
            response = client.post(f"https://api.line.me/v2/bot/user/all/richmenu/{menu_id}")
            response.raise_for_status()
        except Exception:
            print(f"Menu created: {menu_id}; setup incomplete. Check LINE console before rerunning.")
            raise
    print(f"Default rich menu: {menu_id}")


if __name__ == "__main__":
    main()
