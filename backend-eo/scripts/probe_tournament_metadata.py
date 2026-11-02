"""Read tournament seasons without catalog imports or database connections."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.test_settings")
import django
django.setup()
from apps.sofascore.public_pages import read_page, Unavailable

try:
    page = read_page("https://www.sofascore.com/pt/football/tournament/brazil/brasileirao-serie-a/325", metadata_only=True)
    props = page["props"]
    print("Final URL:", page["url"])
    print("Tournament:", props["uniqueTournament"]["id"], props["uniqueTournament"]["name"])
    print("Seasons:", len(props.get("seasons", [])))
    print([(s.get("id"), s.get("year") or s.get("name")) for s in props.get("seasons", [])[:8]])
except Unavailable as exc:
    print(type(exc).__name__ + ":", str(exc))
