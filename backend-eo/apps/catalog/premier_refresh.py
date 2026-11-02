"""Scoped scheduled refresh from public files; no sports API requests."""
import re
import shutil
from pathlib import Path

import requests
from curl_cffi import requests as browser_requests
from django.conf import settings
from django.utils import timezone

from apps.sofascore.models import ApiCache
from .premier_league import RESULTS_URL, import_season, load_results, parse_amendments

PUBLICATIONS_URL = "https://www.premierleague.com/en/media/publications"


def refresh_season():
    root = Path(settings.BASE_DIR) / ".collector" / "premier-league-2026-27"
    root.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(settings.BASE_DIR) / "data/premier-league/2026-27/fixtures.json", root / "fixtures.json")
    warnings = []
    state = ApiCache.objects.filter(cache_key="premier-documents:96668").first()
    if not state or state.fetched_at.date() != timezone.now().date():
        try:
            response = browser_requests.get(PUBLICATIONS_URL, impersonate="chrome", timeout=30, allow_redirects=False)
            if response.status_code != 200:
                raise ValueError(f"Publicações oficiais: HTTP {response.status_code}.")
            urls = list(dict.fromkeys(re.findall(
                r'https://resources\.premierleague\.pulselive\.com/[^"<>\s]+/Fixture-Amendments-\d+-Season-2026-27[^"<>\s]*\.pdf', response.text)))
            if not urls:
                raise ValueError("Nenhuma circular oficial da temporada encontrada.")
            if len(urls) > 40:
                raise ValueError("Quantidade inesperada de circulares oficiais.")
            import json
            from datetime import datetime
            games = json.loads((root / "fixtures.json").read_text(encoding="utf-8"))
            for game in games:
                game["date"] = datetime.fromisoformat(game["date"])
            for url in urls:
                destination = root / url.rsplit("/", 1)[-1]
                if destination.exists():
                    continue
                document = browser_requests.get(url, impersonate="chrome", timeout=45, allow_redirects=False)
                if document.status_code != 200 or not document.content.startswith(b"%PDF"):
                    raise ValueError(f"Circular oficial indisponível: HTTP {document.status_code}.")
                temporary = destination.with_suffix(".tmp")
                temporary.write_bytes(document.content)
                if not parse_amendments(temporary, games):
                    raise ValueError("Circular oficial não pôde ser interpretada.")
                temporary.replace(destination)
            ApiCache.objects.update_or_create(cache_key="premier-documents:96668", defaults={
                "kind": "official", "payload": {"urls": urls}, "fetched_at": timezone.now()})
        except Exception as exc:
            warnings.append(str(exc))
    response = requests.get(RESULTS_URL, timeout=30, allow_redirects=False, headers={"User-Agent": "EntreOdds/1.0"})
    if response.status_code != 200 or not response.content.decode("utf-8-sig").startswith("Div,"):
        raise ValueError(f"Resultados públicos indisponíveis: HTTP {response.status_code}.")
    temporary = root / "results.tmp"
    temporary.write_bytes(response.content)
    load_results(temporary)
    temporary.replace(root / "E0-2627.csv")
    summary = import_season(root, apply=True)
    summary["warnings"] = warnings
    return summary
