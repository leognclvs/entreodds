"""Direct JSON probe, explicitly authorized by the user after HTML-only mode."""
from curl_cffi import requests
import sys

host = "api.sofascore.com" if "--canonical-host" in sys.argv else "www.sofascore.com"
url = f"https://{host}/api/v1/event/16363904/statistics"
response = requests.get(url, impersonate="chrome", timeout=30, allow_redirects=False,
                        headers={"Accept": "application/json", "Referer": "https://www.sofascore.com/football/match/chelsea-manchester-united/mcYb"})
print("HTTP", response.status_code, "type", response.headers.get("content-type"), "bytes", len(response.content))
if response.status_code == 200:
    data = response.json()
    print("periods:", [(p.get("period"), sum(len(g.get("statisticsItems", [])) for g in p.get("groups", []))) for p in data.get("statistics", [])])
else:
    print("Access unavailable; no challenge bypass attempted.")
