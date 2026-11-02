"""Download only the linked Premier League 2026/27 public CSV, not an API."""
from pathlib import Path
import requests

destination = Path(__file__).resolve().parents[2] / ".sofascore-probe" / "premier-official" / "E0-2627.csv"
url = "https://football-data.co.uk/mmz4281/2627/E0.csv"
response = requests.get(url, timeout=30, headers={"User-Agent": "EntreOdds/1.0"})
print("results CSV", response.status_code, len(response.content), flush=True)
response.raise_for_status()
text = response.content.decode("utf-8-sig")
if not text.startswith("Div,"):
    print("Header:", repr(text[:150]), flush=True)
    raise ValueError("A fonte não retornou o CSV esperado.")
destination.write_bytes(response.content)
