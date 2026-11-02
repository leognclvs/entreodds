"""Inspect only public match HTML, never API requests."""
import json
from html.parser import HTMLParser
from curl_cffi import requests


class Data(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.body = ""

    def handle_starttag(self, tag, attrs):
        if tag == "script" and dict(attrs).get("id") == "__NEXT_DATA__":
            self.inside = True

    def handle_data(self, value):
        if self.inside:
            self.body += value

    def handle_endtag(self, tag):
        if tag == "script":
            self.inside = False


url = "https://www.sofascore.com/pt/football/match/chelsea-manchester-united/mcYb"
response = requests.get(url, impersonate="chrome", timeout=30, allow_redirects=False)
print("HTTP", response.status_code)
response.raise_for_status()
parser = Data()
parser.feed(response.text)
props = json.loads(parser.body)["props"]["pageProps"]
print("page keys:", list(props))
print("event:", props.get("event", {}).get("id"))
print("lineups:", bool(props.get("lineups")), "statistics:", bool(props.get("statistics")))
print("raw statistic tokens:", {key: response.text.count(key) for key in ("minutesPlayed", "totalPass", "lineups", "statistics", "heatmap")})
