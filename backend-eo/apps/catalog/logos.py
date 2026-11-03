"""Football-logos.cc public HTML directory and verified local PNG downloads."""
import io
import re
import time
import unicodedata
from datetime import timedelta
from html.parser import HTMLParser
from urllib.parse import urlsplit

import requests
from PIL import Image
from django.core.cache import cache
from django.core.files.base import ContentFile

COUNTRIES = {"brazil": "brazil", "brasil": "brazil", "england": "england", "inglaterra": "england",
             "spain": "spain", "espanha": "spain", "germany": "germany", "alemanha": "germany",
             "france": "france", "franca": "france", "italy": "italy", "italia": "italy",
             "argentina": "argentina", "portugal": "portugal", "netherlands": "netherlands",
             "united states": "usa", "united states of america": "usa", "usa": "usa",
             "south korea": "south-korea", "czechia": "czech-republic"}
ALIASES = {
    "tottenham hotspur": "tottenham", "brighton hove albion": "brighton", "brighton and hove albion": "brighton",
    "west ham united": "west ham", "wolverhampton": "wolverhampton wanderers", "wolves": "wolverhampton wanderers",
    "manchester utd": "manchester united", "ipswich town": "ipswich", "leicester city": "leicester",
    "premier league": "english premier league", "campeonato brasileiro serie a": "brazilian serie a",
    "brasileirao serie a": "brazilian serie a", "laliga": "la liga",
    "athletic club": "athletic club bilbao", "atletico de madrid": "atletico madrid",
    "athletico": "atletico paranaense", "athletico paranaense": "atletico paranaense",
    "internacional": "internacional porto alegre", "sport recife": "sport club do recife",
    "botafogo": "botafogo fr", "remo": "clube do remo",
    "1. fc koln": "cologne", "bayer 04 leverkusen": "bayer leverkusen", "borussia m'gladbach": "borussia monchengladbach",
    "brasileirao serie b": "brazilian serie b", "brasileirao serie c": "brazilian serie c",
    "abc": "abc futebol clube", "asa": "asa de arapiraca",
    "aa altos": "associacao atletica de altos",
    "aa aparecidense": "associacao atletica aparecidense",
    "ad iguatu": "associacao desportiva iguatu",
    "america rn": "america de natal",
    "araguaina": "araguaina futebol e regatas",
    "atletico alagoinhas": "atletico de alagoinhas",
    "atletico cearense": "futebol clube atletico cearense",
    "blumenau ec": "blumenau esporte clube",
    "brasiliense": "brasiliense futebol clube",
    "capital cf": "capital clube de futebol",
    "ceilandia": "ceilandia esporte clube",
    "central sc": "central sport club",
    "club laguna": "clube laguna saf",
    "ferroviario": "ferroviario atletico clube",
    "fluminense pi": "fluminense esporte clube",
    "gas": "gremio atletico sampaio gas",
    "galvez ec": "galvez esporte clube",
    "gama": "sociedade esportiva do gama",
    "goiatuba ec": "goiatuba esporte clube",
    "guapore fc": "guapore futebol clube",
    "humaita": "sport clube humaita",
    "imperatriz": "sociedade imperatriz de desportos",
    "independencia": "independencia futebol clube",
    "inhumas": "inhumas esporte clube",
    "ivinhema": "ivinhema futebol clube",
    "joinville": "joinville esporte clube",
    "luverdense": "luverdense esporte clube",
    "madureira": "madureira esporte clube",
    "maguary": "associacao atletica maguary",
    "manauara ec": "manauara esporte clube",
    "manaus": "manaus futebol clube",
    "maracana": "maracana esporte clube",
    "mixto": "mixto esporte clube",
    "moto club": "moto club de sao luis",
    "oratorio rc": "oratorio recreativo clube",
    "parnahyba sc": "parnahyba sport club",
    "piaui ec": "piaui esporte clube",
    "portuguesa": "associacao portuguesa de desportos",
    "portuguesa rj": "associacao atletica portuguesa rj",
    "pouso alegre fc": "pouso alegre futebol clube",
    "sampaio correa": "sampaio correa futebol clube",
    "sergipe": "club sportivo sergipe",
    "sousa ec": "sousa esporte clube",
    "tirol cefat": "centro de formacao de atletas tirol",
    "tocantinopolis": "tocantinopolis esporte clube",
    "trem": "trem desportivo clube",
    "tuna luso": "tuna luso brasileira",
    "uberlandia ec": "uberlandia esporte clube",
    "agua santa": "esporte clube agua santa",
    "aguia de maraba fc": "aguia de maraba futebol clube",
    "operario mt": "operario varzea grandense",
    "nacional am": "nacional futebol clube", "brasileirao serie d": "brazilian serie d", "segunda liga": "liga portugal 2", "crb": "clube de regatas brasil",
    "darmstadt 98": "sv darmstadt 98", "rot weiss essen": "essen", "vfl bochum 1848": "vfl bochum",
    "academica coimbra": "academica de coimbra", "academico viseu fc": "academico de viseu", "cd nacional": "nacional da madeira",
    "cf estrela amadora": "estrela da amadora", "chaves": "grupo desportivo de chaves", "torreense": "s c u torreense",
    "vitoria sc": "vitoria de guimaraes", "wrexham": "wrexham afc", "operario pr": "operario ferroviario",
    "fc bayern munchen": "bayern munich", "sv 07 elversberg": "sv elversberg", "sv werder bremen": "werder bremen",
}


class LogoError(ValueError):
    pass


def normalize(name):
    value = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    value = " ".join(re.findall(r"[a-z0-9]+", value))
    return " ".join(w for w in value.split() if w not in {"fc", "cf", "afc", "sc", "ec", "cr", "ac", "club", "futebol", "football"})


def country_slug(country):
    normalized = normalize(country)
    slug = COUNTRIES.get(normalized, normalized.replace(" ", "-"))
    if not re.fullmatch(r"[a-z][a-z-]{1,60}", slug):
        raise LogoError("Informe o país do time para procurar o escudo.")
    return slug


def canonical(name):
    value = normalize(name)
    # Normalize aliases with the same token rules used for team names.
    aliases = {normalize(k): normalize(v) for k, v in ALIASES.items()}
    return aliases.get(value, value)


class DirectoryParser(HTMLParser):
    def __init__(self, country):
        super().__init__(convert_charrefs=True)
        self.country = country
        self.section = ""
        self.card = None
        self.items = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "section" and a.get("data-logo-section"):
            self.section = a.get("id", "")
        if tag == "div" and a.get("data-logo-id"):
            slug = a["data-logo-id"]
            self.card = {"slug": slug, "country": self.country,
                         "kind": "competition" if slug == self.section else "team",
                         "page_url": f"https://football-logos.cc/{self.country}/{slug}/"}
        if tag == "img" and self.card and "/256x256/" in a.get("src", ""):
            self.card["image_url"] = a["src"]
            self.card["name"] = re.sub(r"\s+logo$", "", a.get("alt", ""), flags=re.I).strip()
            if self.card["name"] and valid_asset(self.card["image_url"]):
                self.items[self.card["slug"]] = dict(self.card)
            self.card = None


def valid_asset(url):
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc == "assets.football-logos.cc"
            and re.fullmatch(r"/logos/[a-z-]+/256x256/[a-z0-9._-]+\.png", p.path) is not None
            and not p.query and not p.fragment)


def directory(country, refresh=False):
    slug = country_slug(country)
    key = f"football-logos:{slug}"
    result = None if refresh else cache.get(key)
    if result is not None:
        return result
    try:
        response = requests.get(f"https://football-logos.cc/{slug}/", timeout=20,
                                allow_redirects=False, headers={"User-Agent": "EntreOdds/1.0"})
        if response.status_code != 200:
            raise LogoError(f"Diretório de {country}: HTTP {response.status_code}.")
        parser = DirectoryParser(slug)
        parser.feed(response.text)
    except requests.RequestException as exc:
        raise LogoError(f"Falha ao consultar football-logos.cc: {exc}") from exc
    result = list(parser.items.values())
    if not result:
        raise LogoError("A página não trouxe escudos reconhecidos.")
    cache.set(key, result, int(timedelta(hours=12).total_seconds()))
    return result


def matches(obj, entries, kind="team"):
    names = {canonical(obj.name)}
    if getattr(obj, "short_name", ""):
        names.add(canonical(obj.short_name))
    return [item for item in entries if item["kind"] == kind and canonical(item["name"]) in names]


def save_logo(obj, item, replace=False):
    if obj.logo and obj.logo.storage.exists(obj.logo.name) and not replace:
        return False
    url = item["image_url"]
    if not valid_asset(url):
        raise LogoError("Use um PNG de 256 px do domínio assets.football-logos.cc.")
    try:
        with requests.get(url, timeout=15, stream=True, allow_redirects=False,
                          headers={"Referer": item["page_url"], "User-Agent": "Mozilla/5.0"}) as response:
            if response.status_code != 200:
                raise LogoError(f"Escudo respondeu HTTP {response.status_code}.")
            content = bytearray()
            for chunk in response.iter_content(65536):
                content.extend(chunk)
                if len(content) > 2 * 1024 * 1024:
                    raise LogoError("Escudo excede 2 MB.")
        with Image.open(io.BytesIO(content)) as image:
            if image.format != "PNG" or image.size != (256, 256):
                raise LogoError("O arquivo não é um PNG de 256 × 256 válido.")
            image.verify()
    except (requests.RequestException, OSError) as exc:
        raise LogoError(f"Falha ao validar o escudo: {exc}") from exc
    obj.logo.save(urlsplit(url).path.rsplit("/", 1)[-1], ContentFile(bytes(content)), save=False)
    obj.logo_source_url = item["page_url"]
    obj.save(update_fields=["logo", "logo_source_url"])
    return True


def sync_logos(*, replace=False, dry_run=False, report=None):
    from .models import Competition, Team
    result = {"saved": 0, "existing": 0, "unmatched": [], "errors": []}
    unavailable = {}
    for kind, model in (("competition", Competition), ("team", Team)):
        # Clubs known only from historic transfers can have no reliable country;
        # never assign their crest from a global name guess.
        objects = model.objects.order_by("country", "name")
        if kind == "team":
            objects = objects.prefetch_related("participacoes__competition")
        for obj in objects.iterator(chunk_size=100):
            if obj.logo and not replace and obj.logo.storage.exists(obj.logo.name):
                result["existing"] += 1
                continue
            country = obj.country
            if not country:
                country = next((membership.competition.country for membership in obj.participacoes.all() if membership.competition and membership.competition.country), "") if kind == "team" else ""
            if not country:
                result["unmatched"].append({"kind": kind, "id": str(obj.pk), "name": obj.name, "reason": "País não identificado"})
                continue
            try:
                if country in unavailable:
                    raise LogoError(unavailable[country])
                try:
                    items = directory(country)
                    if country == "Wales":  # clubes galeses da pirâmide inglesa ficam na pasta da Inglaterra
                        items = items + directory("England")
                except LogoError as exc:
                    unavailable[country] = str(exc)
                    raise
                found = matches(obj, items, kind)
                if len(found) != 1:
                    result["unmatched"].append({"kind": kind, "id": str(obj.pk), "name": obj.name, "reason": "Correspondência ausente ou ambígua"})
                    continue
                if dry_run or save_logo(obj, found[0], replace):
                    result["saved"] += 1
                    if report:
                        report(kind, obj.name, found[0])
                    if not dry_run:
                        time.sleep(0.2)
            except LogoError as exc:
                result["errors"].append({"name": obj.name, "reason": str(exc)})
    return result
