"""Conservative spelling aliases; never fuzzy-match arbitrary text to actions."""
import re
import unicodedata


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text.lower()).replace("ํา", "ำ")
    text = text.translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))
    text = re.sub(r"\s+", "", text)
    for old, new in (("คำนวน", "คำนวณ"), ("สัวสดี", "สวัสดี"),
                     ("ไห้", "ให้"), ("ใด้", "ได้"), ("ยังใง", "ยังไง"),
                     ("เท่าไหร", "เท่าไหร่")):
        if old == "เท่าไหร":
            text = re.sub("เท่าไหร(?!่)", new, text)
        else:
            text = text.replace(old, new)
    return text
