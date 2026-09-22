"""Create a reproducible, code-drawn LINE menu (no external image service)."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from app.flex_templates import build_welcome_flex, build_tax_result_flex, build_deduction_list_flex
from app.tax_calculator import calculate_tax
from scripts.set_rich_menu import BUTTONS


def main():
    font_path = Path("C:/Windows/Fonts/tahoma.ttf")
    if not font_path.exists():
        raise SystemExit("Set font_path to an installed Thai font to regenerate the image.")
    image = Image.new("RGB", (2500, 1686), "#102B25")
    draw = ImageDraw.Draw(image)
    title = ImageFont.truetype(str(font_path), 76)
    subtitle = ImageFont.truetype(str(font_path), 36)
    number = ImageFont.truetype(str(font_path), 86)
    descriptions = ["เริ่มประเมินภาษีจากเงินเดือนทั้งปี", "ค้นคำตอบจากฐานความรู้ภาษี", "สำรวจสิทธิและเงื่อนไขลดหย่อน", "รู้จักผู้ช่วยภาษีและขอบเขตบริการ"]
    for i, (label, _) in enumerate(BUTTONS):
        x, y = (i % 2) * 1250, (i // 2) * 843
        draw.rounded_rectangle((x+24, y+24, x+1226, y+819), radius=48, fill="#E7F3ED" if i == 0 else "#FFFFFF")
        draw.rounded_rectangle((x+84, y+88, x+284, y+288), radius=48, fill="#147D58")
        draw.text((x+124, y+124), f"0{i+1}", font=number, fill="white")
        draw.text((x+84, y+376), label, font=title, fill="#123E31")
        draw.text((x+84, y+514), descriptions[i], font=subtitle, fill="#536F64")
        draw.text((x+84, y+708), "TAX ASSISTANT   /   แตะเพื่อเริ่ม", font=subtitle, fill="#147D58")
    Path("assets/flex_preview").mkdir(parents=True, exist_ok=True)
    image.save("assets/rich_menu.png")
    for name, payload in {"welcome": build_welcome_flex(), "deductions": build_deduction_list_flex(),
                          "result": build_tax_result_flex(calculate_tax(480000, "single", 0, 9000))}.items():
        Path(f"assets/flex_preview/{name}.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
