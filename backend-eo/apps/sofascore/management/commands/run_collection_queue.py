"""Coleta várias ligas em sequência, com pausa automática quando o Sofascore bloqueia.

Para cada liga da fila: cadastra (descobre a temporada atual), coleta tudo, baixa escudos (football-logos.cc) e fotos de
jogadores. Ao primeiro 403/429 espera `--cooldown` minutos sem fazer NENHUM pedido e tenta de novo — nunca contorna o
bloqueio. O que já foi coletado fica marcado e é pulado na retomada. O estado vai para um JSON para acompanhamento.
"""
import json
import re
import time
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, close_old_connections
from django.utils import timezone

from apps.sofascore import client
from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague
from apps.sofascore.sync import enqueue, process_next

BASE = "https://www.sofascore.com/football/tournament"
#: Ordem combinada com o dono do projeto (ligas de pontos corridos primeiro; copas e fases depois, quando o site suportar).
QUEUE = [
    {"key": "primeira-liga", "tid": 238, "url": f"{BASE}/portugal/liga-portugal-betclic/238", "country": "Portugal"},
    {"key": "brasileirao-serie-b", "tid": 390, "url": f"{BASE}/brazil/brasileirao-serie-b/390", "country": "Brazil"},
    {"key": "efl-championship", "tid": 18, "url": f"{BASE}/england/championship/18", "country": "England"},
    {"key": "bundesliga-2", "tid": 44, "url": f"{BASE}/germany/2-bundesliga/44", "country": "Germany"},
    {"key": "segunda-liga", "tid": 239, "url": f"{BASE}/portugal/liga-portugal-2/239", "country": "Portugal"},
    {"key": "efl-league-one", "tid": 24, "url": f"{BASE}/england/league-one/24", "country": "England"},
    {"key": "efl-league-two", "tid": 25, "url": f"{BASE}/england/league-two/25", "country": "England"},
    {"key": "3-liga", "tid": 491, "url": f"{BASE}/germany/3-liga/491", "country": "Germany"},
    {"key": "brasileirao-serie-c", "tid": 1281, "url": f"{BASE}/brazil/brasileirao-serie-c/1281", "country": "Brazil"},
    {"key": "brasileirao-serie-d", "tid": 10326, "url": f"{BASE}/brazil/brasileirao-serie-d/10326", "country": "Brazil"},
    {"key": "copa-do-brasil", "tid": 373, "url": f"{BASE}/brazil/copa-do-brasil/373", "country": "Brazil"},
    {"key": "fa-cup", "tid": 19, "url": f"{BASE}/england/fa-cup/19", "country": "England"},
    {"key": "efl-cup", "tid": 21, "url": f"{BASE}/england/efl-cup/21", "country": "England"},
    {"key": "dfb-pokal", "tid": 217, "url": f"{BASE}/germany/dfb-pokal/217", "country": "Germany"},
    {"key": "taca-de-portugal", "tid": 336, "url": f"{BASE}/portugal/taca-de-portugal/336", "country": "Portugal"},
    {"key": "champions-league", "tid": 7, "url": f"{BASE}/europe/uefa-champions-league/7", "country": "Europe"},
    {"key": "europa-league", "tid": 679, "url": f"{BASE}/europe/uefa-europa-league/679", "country": "Europe"},
    {"key": "conference-league", "tid": 17015, "url": f"{BASE}/europe/uefa-conference-league/17015", "country": "Europe"},
    {"key": "libertadores", "tid": 384, "url": f"{BASE}/south-america/copa-libertadores/384", "country": "South America"},
    {"key": "sudamericana", "tid": 480, "url": f"{BASE}/south-america/copa-sudamericana/480", "country": "South America"},
    {"key": "serie-a-italia", "tid": 23, "url": f"{BASE}/italy/serie-a/23", "country": "Italy"},
    {"key": "serie-b-italia", "tid": 53, "url": f"{BASE}/italy/serie-b/53", "country": "Italy"},
    {"key": "coppa-italia", "tid": 328, "url": f"{BASE}/italy/coppa-italia/328", "country": "Italy"},
    {"key": "ligue-1", "tid": 34, "url": f"{BASE}/france/ligue-1/34", "country": "France"},
    {"key": "ligue-2", "tid": 182, "url": f"{BASE}/france/ligue-2/182", "country": "France"},
    {"key": "coupe-de-france", "tid": 335, "url": f"{BASE}/france/coupe-de-france/335", "country": "France"},
    {"key": "laliga", "tid": 8, "url": f"{BASE}/spain/laliga/8", "country": "Spain"},
    {"key": "laliga-2", "tid": 54, "url": f"{BASE}/spain/laliga-2/54", "country": "Spain"},
    {"key": "copa-del-rey", "tid": 329, "url": f"{BASE}/spain/copa-del-rey/329", "country": "Spain"},
    {"key": "paulista-a1", "tid": 372, "url": f"{BASE}/brazil/paulista-serie-a1/372", "country": "Brazil"},
    {"key": "paulista-a2", "tid": 1234, "url": f"{BASE}/brazil/paulista-serie-a2/1234", "country": "Brazil"},
    {"key": "paranaense", "tid": 382, "url": f"{BASE}/brazil/paranaense/382", "country": "Brazil"},
    {"key": "paranaense-2", "tid": 20096, "url": f"{BASE}/brazil/paranaense-2a-divisao/20096", "country": "Brazil"},
]
# Temporadas anteriores (25/26, 24/25, 23/24), uma entrada por campeonato e temporada; a chave vira o slug (ex.: bundesliga-2526).
# Regras conferidas em docs/regras-alemanha-2324-2526.md e docs/regras-portugal-2324-2526.md.
for _slug, _tid, _path, _country in (
    ("bundesliga", 35, "germany/bundesliga/35", "Germany"),
    ("bundesliga-2", 44, "germany/2-bundesliga/44", "Germany"),
    ("3-liga", 491, "germany/3-liga/491", "Germany"),
    ("dfb-pokal", 217, "germany/dfb-pokal/217", "Germany"),
    ("primeira-liga", 238, "portugal/liga-portugal-betclic/238", "Portugal"),
    ("segunda-liga", 239, "portugal/liga-portugal-2/239", "Portugal"),
    ("taca-de-portugal", 336, "portugal/taca-de-portugal/336", "Portugal"),
):
    for _year in (2025, 2024, 2023):
        QUEUE.append({"key": f"{_slug}-{str(_year)[2:]}{str(_year + 1)[2:]}", "slug": _slug, "tid": _tid, "year": _year,
                      "url": f"{BASE}/{_path}", "country": _country})
# Campeonatos pedidos em 04/11/2026, AINDA NÃO coletados: ficam fora da fila padrão porque cada um precisa ter as regras conferidas
# antes (docs/) e só rodam com `--only <chave>`. IDs achados por busca; "verificar" = há mais de um ID no Sofascore ou o ID foi inferido
# (o cadastro falha se o ID não bater com a página, então não grava dado errado).
CANDIDATES = []
for _key, _tid, _path, _country in (
    # Alemanha
    ("dfl-supercup", 799, "germany/super-cup/799", "Germany"),
    ("regionalliga-nord", 42, "germany-amateur/regionalliga-nord/42", "Germany"),
    ("regionalliga-nordost", 1083, "germany/regionalliga-nordost/1083", "Germany"),
    ("regionalliga-west", 493, "germany-amateur/regionalliga-west/493", "Germany"),
    ("regionalliga-sudwest", 1079, "germany-amateur/regionalliga-sudwest/1079", "Germany"),
    ("regionalliga-bayern", 1085, "germany-amateur/regionalliga-bayern/1085", "Germany"),
    # América do Sul
    ("recopa-sul-americana", 490, "south-america/conmebol-recopa/490", "South America"),
    # Brasil
    ("supercopa-do-brasil", 14602, "brazil/supercopa-do-brasil/14602", "Brazil"),
    ("copa-sul-sudeste", 33495, "brazil/copa-sul-sudeste/33495", "Brazil"),
    ("paulista-a3", 1614, "brazil/paulista-serie-a3/1614", "Brazil"),
    ("paranaense-3", 28750, "brazil/paranaense-3-divisao/28750", "Brazil"),
    ("carioca", 92, "brazil/carioca/92", "Brazil"),
    ("carioca-a2", 18644, "brazil/carioca-serie-a2/18644", "Brazil"),
    ("mineiro-modulo-1", 379, "brazil/mineiro-modulo-i/379", "Brazil"),
    ("mineiro-modulo-2", 20069, "brazil/mineiro-modulo-ii/20069", "Brazil"),
    ("gaucho-a1", 377, "brazil/gaucho/377", "Brazil"),
    ("gaucho-a2", 18643, "brazil/gaucho-serie-a2/18643", "Brazil"),
    ("gaucho-b", 21133, "brazil/gaucho-serie-b/21133", "Brazil"),
    ("catarinense", 376, "brazil/catarinense/376", "Brazil"),
    ("catarinense-b", 20070, "brazil/catarinense-serie-b/20070", "Brazil"),
    ("catarinense-c", 21065, "brazil/catarinense-serie-c/21065", "Brazil"),
    # Espanha
    ("supercopa-de-espana", 213, "spain/supercopa-de-espana/213", "Spain"),
    ("primera-federacion", 17073, "spain/primera-federacion/17073", "Spain"),
    ("segunda-federacion", 544, "spain/segunda-federacion/544", "Spain"),
    # Europa
    ("supercopa-uefa", 465, "europe/uefa-super-cup/465", "Europe"),
    # França
    ("trophee-des-champions", 339, "france/trophee-des-champions/339", "France"),
    ("national", 183, "france/national-1/183", "France"),  # confirmado pelo usuário (national-1/183)
    ("national-2", 28153, "france/national-2/28153", "France"),
    # Inglaterra
    ("community-shield", 346, "england/community-shield/346", "England"),
    ("efl-trophy", 334, "england/football-league-trophy/334", "England"),
    ("national-league", 173, "england/national-league/173", "England"),
    ("national-league-north", 176, "england-amateur/national-league-north/176", "England"),
    ("national-league-south", 174, "england-amateur/national-league-south/174", "England"),
    ("fa-trophy", 628, "england-amateur/fa-trophy/628", "England"),
    # Itália (Serie C e D são um torneio por girone no Sofascore)
    ("supercoppa-italiana", 341, "italy/supercoppa-italiana/341", "Italy"),
    ("serie-c-girone-a", 11445, "italy/serie-c-girone-a/11445", "Italy"),
    ("serie-c-girone-b", 11447, "italy/serie-c-girone-b/11447", "Italy"),
    ("serie-c-girone-c", 11446, "italy/serie-c-girone-c/11446", "Italy"),
    ("serie-c-playoffs", 11452, "italy/serie-c-playoffs/11452", "Italy"),
    ("coppa-italia-serie-c", 824, "italy/coppa-italia-serie-c/824", "Italy"),
    ("serie-d-girone-a", 1374, "italy/serie-d-girone-a/1374", "Italy"),
    ("serie-d-girone-b", 1376, "italy/serie-d-girone-b/1376", "Italy"),
    ("serie-d-girone-c", 1378, "italy/serie-d-girone-c/1378", "Italy"),  # ID inferido
    ("serie-d-girone-d", 1380, "italy/serie-d-girone-d/1380", "Italy"),
    ("serie-d-girone-e", 1382, "italy/serie-d-girone-e/1382", "Italy"),
    ("serie-d-girone-f", 1384, "italy/serie-d-girone-f/1384", "Italy"),
    ("serie-d-girone-g", 1386, "italy/serie-d-girone-g/1386", "Italy"),  # ID inferido
    ("serie-d-girone-h", 1388, "italy/serie-d-girone-h/1388", "Italy"),
    ("serie-d-girone-i", 1390, "italy/serie-d-girone-i/1390", "Italy"),
    ("serie-d-poule-scudetto", 1710, "italy/serie-d-poule-scudetto/1710", "Italy"),
    # Mundial (seção nova)
    ("mundial-de-clubes", 357, "world/club-world-championship/357", "World"),
    ("copa-intercontinental", 23674, "world/fifa-intercontinental-cup/23674", "World"),
    ("copa-do-mundo", 16, "world/world-championship/16", "World"),
    # Portugal
    ("supertaca", 345, "portugal/supertaca/345", "Portugal"),
    ("taca-da-liga", 327, "portugal/taca-da-liga/327", "Portugal"),
    ("liga-3", 17101, "portugal/liga-3/17101", "Portugal"),
    ("campeonato-de-portugal", 10093, "portugal/campeonato-de-portugal/10093", "Portugal"),
):
    CANDIDATES.append({"key": _key, "tid": _tid, "url": f"{BASE}/{_path}", "country": _country})
BLOCK = re.compile(r"HTTP (403|429)|bloque", re.I)


def start_year(season):
    """'26/27' -> 2026; '2026' -> 2026 (para escolher a temporada mais recente)."""
    label = str(season.get("year") or season.get("name") or "")
    m = re.search(r"(\d{4})|(\d{2})/(\d{2})", label)
    if not m:
        return 0
    if m.group(1):
        return int(m.group(1))
    yy = int(m.group(2))
    return (2000 + yy) if yy < 70 else (1900 + yy)  # "99/00" é 1999, não 2099


class Command(BaseCommand):
    help = "Coleta, em fila, ligas + escudos + fotos, pausando quando o Sofascore bloqueia."

    def add_arguments(self, parser):
        parser.add_argument("--only", nargs="*", help="Chaves da fila a processar (padrão: todas, na ordem).")
        parser.add_argument("--cooldown", type=int, default=90, help="Minutos de pausa depois de um bloqueio (padrão 90).")
        parser.add_argument("--between", type=int, default=10, help="Minutos de pausa entre ligas (padrão 10).")
        parser.add_argument("--max-blocks", type=int, default=6, help="Bloqueios seguidos tolerados por etapa antes de desistir.")
        parser.add_argument("--register-only", action="store_true", help="Só cadastra as ligas (consulta a temporada), sem coletar.")
        parser.add_argument("--sem-fotos", action="store_true", help="Não baixa escudos nem fotos (ficam em arquivos locais do repositório): serve para um computador só de coleta; as fotos saem depois no PC principal.")
        parser.add_argument("--state", default="collection_queue_state.json", help="Arquivo de estado (JSON).")

    # ── infraestrutura ───────────────────────────────────────────────────
    def log(self, message):
        line = f"[{timezone.localtime():%d/%m %H:%M}] {message}"
        self.stdout.write(line)
        self.stdout.flush()

    def save_state(self, **fields):
        self.state.update(fields)
        self.state["updated_at"] = timezone.now().isoformat()
        Path(self.state_path).write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")

    def retry_db(self, function, *args, **kwargs):
        """Queda de rede/DNS com o banco remoto: espera e repete em vez de derrubar a fila."""
        for attempt in range(1, 9):
            try:
                close_old_connections()
                return function(*args, **kwargs)
            except OperationalError as exc:
                self.log(f"Banco inacessível ({attempt}/8): {str(exc).splitlines()[0][:90]}")
                time.sleep(30 * attempt)
        raise CommandError("Banco de dados inacessível por muito tempo.")

    def cool_down(self, why):
        minutes = self.cooldown
        self.log(f"Sofascore bloqueou ({why}). Pausando {minutes} min sem fazer pedidos…")
        self.save_state(status="aguardando-bloqueio", blocked_until=(timezone.now() + timedelta(minutes=minutes)).isoformat())
        time.sleep(minutes * 60)

    # ── etapas ───────────────────────────────────────────────────────────
    def register(self, item):
        year = item.get("year")  # temporada específica (início do ano); sem isso, a mais recente
        existing = None if year else TrackedLeague.objects.filter(tournament_id=item["tid"]).order_by("-season_id").first()
        meta = None
        transient = 0
        for attempt in range(1, self.max_blocks + 1):
            try:
                meta = client.tournament_meta(item["tid"], item["url"])
                break
            except Exception as exc:  # bloqueio, rede ou página inesperada
                if BLOCK.search(str(exc)):
                    self.cool_down(str(exc)[:80])
                    continue
                if re.search(r"timed out|timeout|Could not resolve|Connection (reset|refused)", str(exc), re.I) and transient < 5:
                    transient += 1  # queda de rede passageira: espera e tenta de novo em vez de derrubar a fila
                    self.log(f"Rede instável ao consultar a temporada ({transient}/5); nova tentativa em {30 * transient}s.")
                    time.sleep(30 * transient)
                    continue
                if existing:
                    self.log(f"Consulta de temporadas falhou ({str(exc)[:80]}); usando a liga já cadastrada.")
                    return existing
                raise
        if meta is None:
            raise CommandError("Bloqueios seguidos ao consultar a temporada.")
        if year:
            season = next((s for s in meta["seasons"] if start_year(s) == year), None)
            if season is None:
                raise CommandError(f"A temporada {year} não existe para o torneio {item['tid']}.")
        else:
            season = max(meta["seasons"], key=start_year)
        league = TrackedLeague.objects.filter(tournament_id=item["tid"], season_id=season["id"]).first()
        if league:
            return league
        label = str(season.get("year") or season.get("name"))
        slug = f"{item.get('slug', item['key'])}-{re.sub(r'[^0-9]', '', label)}"
        league = TrackedLeague.objects.create(
            tournament_id=item["tid"], season_id=season["id"], season_label=label, name=getattr(settings, "COMPETITION_NAME_OVERRIDES", {}).get(item["tid"], meta["name"]), country=meta["country"] or item["country"],
            slug=slug, is_active=False, sort_order=50, source_url=item["url"], sync_enabled=False, sync_interval_minutes=1440)
        self.log(f"Liga cadastrada: {league.name} {label} (torneio {league.tournament_id}, temporada {league.season_id}).")
        return league

    def collect(self, league):
        blocks = 0
        for attempt in range(1, 12):
            self.retry_db(self.close_interrupted, league)
            run = self.retry_db(enqueue, league)
            self.log(f"{league.name}: coleta #{run.pk} ({run.status})")
            while self.retry_db(process_next, league):
                pass
            run = self.retry_db(lambda: SyncRun.objects.filter(league=league).order_by("-pk").first())
            self.save_state(current_run=run.pk, progress=f"{run.progress}/{run.total}")
            if run.status in ("running", "pending"):
                # Uma queda de rede/DNS (ou a máquina suspensa) interrompeu a coleta no meio: não está concluída.
                self.log(f"{league.name}: coleta #{run.pk} ficou {run.status} ({run.progress}/{run.total}); retomando.")
                continue
            self.log(f"{league.name}: coleta #{run.pk} terminou como {run.status} ({run.progress}/{run.total}).")
            if run.status == "failed" and BLOCK.search(run.error or ""):
                blocks += 1
                if blocks > self.max_blocks:
                    raise CommandError("Bloqueios demais; fila interrompida.")
                self.cool_down(run.error[:80])
                continue
            if run.status == "failed":
                raise CommandError(f"Coleta falhou: {run.error[:200]}")
            if BLOCK.search(run.error or ""):
                blocks += 1
                self.cool_down(run.error[:80])
                continue
            pending = sum(v.get("unavailable", 0) for v in run.coverage.values() if isinstance(v, dict))
            if pending and attempt < 4:
                # Timeouts de rede: limpa as marcas incompletas das partidas para refazê-las.
                self.log(f"{league.name}: {pending} recursos indisponíveis; refazendo as partidas incompletas.")
                self.retry_db(self.clear_incomplete, league)
                continue
            return run
        raise CommandError("Coleta não estabilizou.")

    @staticmethod
    def close_interrupted(league):
        SyncRun.objects.filter(league=league, status="running").update(status="partial", finished_at=timezone.now(), current="",
                                                                       error="Interrompido; coleta retomada pela fila.")

    @staticmethod
    def clear_incomplete(league):
        from apps.catalog.models import Match
        ids = set(Match.objects.filter(competition__sofascore_id=league.tournament_id, season__sofascore_id=league.season_id)
                  .exclude(sofascore_id=None).values_list("sofascore_id", flat=True))
        for row in ApiCache.objects.filter(cache_key__startswith="postmatch-json:"):
            if int(row.cache_key.split(":")[1]) in ids and not all(row.payload.get("coverage", [True])):
                row.delete()

    def assets(self):
        """Escudos (football-logos.cc) e fotos (Sofascore, 1 req/s). A foto para ao primeiro bloqueio; repete depois da pausa."""
        for attempt in range(1, 4):
            try:
                self.retry_db(call_command, "sync_football_logos")
                break
            except CommandError as exc:
                self.log(f"Escudos: {exc}")
                time.sleep(60)
        for attempt in range(1, self.max_blocks + 1):
            try:
                self.retry_db(call_command, "download_sofascore_logos")  # o que o football-logos.cc não tem
                self.retry_db(call_command, "download_player_photos")
                return
            except CommandError as exc:
                if "bloqueou" in str(exc):
                    self.cool_down("fotos")
                    continue
                raise

    def handle(self, *args, **options):
        self.cooldown, self.max_blocks = options["cooldown"], options["max_blocks"]
        self.sem_fotos = options["sem_fotos"]
        self.state_path = options["state"]
        self.state = {"queue": [i["key"] for i in QUEUE], "done": [], "status": "iniciando"}
        todo = [i for i in QUEUE + CANDIDATES if (i["key"] in options["only"] if options["only"] else i in QUEUE)]
        for index, item in enumerate(todo):
            self.save_state(status="coletando", current=item["key"])
            self.log(f"=== {item['key']} ({index + 1}/{len(todo)}) ===")
            try:
                league = self.retry_db(self.register, item)
                if options["register_only"]:
                    continue
                self.collect(league)
                if not self.sem_fotos:
                    self.assets()
                self.retry_db(TrackedLeague.objects.filter(pk=league.pk).update, is_active=True)
                self.save_state(done=self.state["done"] + [item["key"]], status="liga-concluida", current=None)
                self.log(f"=== {item['key']} CONCLUÍDA ===")
            except CommandError as exc:
                self.save_state(status="erro", error=str(exc))
                self.log(f"ERRO em {item['key']}: {exc}")
                raise
            if index < len(todo) - 1:
                self.log(f"Pausa de {options['between']} min antes da próxima liga.")
                time.sleep(options["between"] * 60)
        self.save_state(status="fila-concluida")
        self.log("Fila concluída.")
