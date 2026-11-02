"""Download and inspect public documents, never sports APIs."""
import re
from pathlib import Path
from io import BytesIO
from curl_cffi import requests
from pypdf import PdfReader

root = Path(__file__).resolve().parents[2] / ".sofascore-probe" / "premier-official"
root.mkdir(parents=True, exist_ok=True)
pages = {
    "publications": "https://www.premierleague.com/en/media/publications",
    "matches": "https://www.premierleague.com/en/matches",
}
for name, url in pages.items():
    r = requests.get(url, impersonate="chrome", timeout=30)
    print(name, r.status_code, len(r.content), flush=True)
    r.encoding = "utf-8"
    (root / f"{name}.html").write_text(r.text, encoding="utf-8")

html = (root / "publications.html").read_text(encoding="utf-8")
urls = list(dict.fromkeys(re.findall(r'https://resources\.premierleague\.pulselive\.com/[^"<>\s]+\.pdf', html)))
urls = [u for u in urls if "/2026/" in u and any(x in u.lower() for x in ("handbook-and-collateral", "amendments", "season-2026-27-by-date"))]
for i, url in enumerate(urls):
    name = url.rsplit("/", 1)[-1]
    destination = root / name
    if not destination.exists():
        r = requests.get(url, impersonate="chrome", timeout=60)
        r.raise_for_status()
        destination.write_bytes(r.content)
    reader = PdfReader(destination)
    text = "\n".join(page.extract_text() or "" for page in reader.pages)
    destination.with_suffix(".txt").write_text(text, encoding="utf-8")
    print(name, len(reader.pages), len(text), url, flush=True)
