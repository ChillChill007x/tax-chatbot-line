"""Explicit offline/online source audit; never run on the webhook request path."""
import concurrent.futures
import hashlib
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    from pypdf import PdfReader
    folder = ROOT / "reports/knowledge-sources"
    folder.mkdir(parents=True, exist_ok=True)
    source_text = (ROOT / "data/imports/2026-10-08/SRC-01_to_SRC-30.md").read_text(encoding="utf-8-sig")
    rows = []
    for section in source_text.split("## ")[1:]:
        title = section.splitlines()[0]
        url = re.search(r"- URL: (https://\S+)", section)[1]
        rows.append({"id": title[:6], "title": title[9:], "provided_url": url,
                     "url": url, "checked_on": "2026-10-08"})
    rows[1]["replacement_url"] = "https://www.rd.go.th/fileadmin/tax_pdf/pit/2568/Ins90_241268.pdf"
    rows[1]["note"] = "Original and search-index candidate returned 404 on 2026-10-08; SRC-03 is an alternative guide, not the same document."

    def fetch(row):
        try:
            with urllib.request.urlopen(urllib.request.Request(row["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as response:
                content = response.read()
                row["resolved_url"] = response.url
            extension = ".pdf" if content.startswith(b"%PDF") else ".html"
            target = folder / (row["id"] + extension)
            target.write_bytes(content)
            row["sha256"] = hashlib.sha256(content).hexdigest()
            row["access_status"] = "fetched"
            if extension == ".pdf":
                text = "\n".join(page.extract_text() or "" for page in PdfReader(target).pages)
            else:
                text = content.decode("utf-8", errors="replace")
                text = re.sub(r"<[^>]+>", " ", text)
            (folder / (row["id"] + ".txt")).write_text(text, encoding="utf-8")
            row["extracted_characters"] = len(text.strip())
            # Successful fetch is not a substantive legal review.
            row["review_status"] = "access_checked_only"
        except Exception as error:
            row["access_status"] = "fetch_failed"
            row["error"] = type(error).__name__ + ": " + str(error)
        return row

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        result = list(pool.map(fetch, rows))
    (folder / "source-access.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps([{k: r[k] for k in ("id", "access_status", "error") if k in r} for r in result]))


if __name__ == "__main__":
    main()
