"""Durable sync queue and HTML-only collection, shared by CLI and admin."""
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from django.db import IntegrityError, OperationalError, transaction
from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from . import client, public_pages as pages
from .models import ApiCache, SyncRun, TrackedLeague
from .catalog_sync import project_cache
from .scope import allows, allowed_pairs, team_ids


def enqueue(league):
    try:
        with transaction.atomic():
            return SyncRun.objects.create(league=league)
    except IntegrityError:
        return SyncRun.objects.get(league=league, status__in=["pending", "running"])


def next_daily_run(daily_time, now):
    """Próxima ocorrência (estritamente depois de `now`) do horário `daily_time` no fuso do site."""
    local_now = timezone.localtime(now)
    candidate = local_now.replace(hour=daily_time.hour, minute=daily_time.minute, second=0, microsecond=0)
    if candidate <= local_now:
        candidate = timezone.make_aware(datetime.combine(local_now.date() + timedelta(days=1), daily_time.replace(tzinfo=None)))
    return candidate


def schedule_due():
    now = timezone.now()
    # A crashed worker must not leave the queue permanently stuck.
    SyncRun.objects.filter(status="running", heartbeat_at__lt=now - timedelta(minutes=15)).update(
        status="failed", error="Worker interrompido; coleta será retomada.", finished_at=now,
    )
    for league in TrackedLeague.objects.filter(is_active=True, sync_enabled=True):
        if not allows(league.tournament_id, league.season_id):
            continue
        if league.next_sync_at is None and league.sync_daily_time:
            # Horário fixo: sem agenda ainda (ex.: ajuste no admin) -> marca o próximo horário, sem coletar fora dele.
            league.next_sync_at = next_daily_run(league.sync_daily_time, now)
            league.save(update_fields=["next_sync_at"])
        elif league.next_sync_at is None or league.next_sync_at <= now:
            enqueue(league)


class _Fetched:
    """Respostas HTTP de uma partida, baixadas em outra thread; `replay` devolve o valor ou relança o erro original."""

    def __init__(self):
        self.items = {}

    def replay(self, name):
        state, value = self.items[name]
        if state == "ok":
            return value
        raise value


class MatchPrefetcher:
    """Baixa (1 req/s, sozinha nesta fase) os JSONs da próxima partida enquanto a atual é gravada no banco."""

    def __init__(self, suffixes):
        self.suffixes = suffixes
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.futures = {}
        self.blocked = None

    def submit(self, eid):
        if eid not in self.futures:
            self.futures[eid] = self.pool.submit(self._fetch, eid)

    def result(self, eid):
        self.submit(eid)
        return self.futures[eid].result()

    def _fetch(self, eid):
        from .json_client import read
        out = _Fetched()

        def call(name, fn):
            if self.blocked:  # a fonte já bloqueou: não insiste com mais requisições
                out.items[name] = ("error", self.blocked)
                return False
            try:
                out.items[name] = ("ok", fn())
            except pages.PageBlocked as exc:
                self.blocked = exc
                out.items[name] = ("error", exc)
                return False
            except Exception as exc:  # o coletor decide (Unavailable = indisponível; o resto = falha)
                out.items[name] = ("error", exc)
            return True

        call("event", lambda: client.load_event(eid))
        state, event = out.items["event"]
        if state == "ok" and event and (event.get("status") or {}).get("type") == "finished":
            for suffix in self.suffixes:
                if not call(suffix, lambda suffix=suffix: read(f"/event/{eid}/{suffix}")):
                    break
        return out

    def close(self):
        for future in self.futures.values():
            future.cancel()
        # Fecha a conexão que a thread abriu com o banco.
        from django.db import connection

        def close_connection():
            try:
                connection.close()
            except Exception:  # limpeza best-effort (ex.: SQLite em memória dos testes é compartilhado entre threads)
                pass
        self.pool.submit(close_connection).result()
        self.pool.shutdown(wait=True)


def round_specs(rounds):
    """Rodadas a buscar, na ordem da fonte: `(número, slug, prefixo)`. Ligas têm só o número; copas têm nome e, às
    vezes, prefixo — e o mesmo número pode aparecer em fases diferentes."""
    seen, specs = set(), []
    for entry in rounds or []:
        number = entry.get("round")
        slug = entry.get("slug") or ""
        # Rodadas numeradas de liga vão até ~60; fases com nome (copas) podem ter códigos altos (ex.: "Playoff round" = 636).
        if not isinstance(number, int) or not 0 < number <= (100000 if slug else 200):
            continue
        spec = (number, slug, entry.get("prefix") or "")
        if spec not in seen:
            seen.add(spec)
            specs.append(spec)
    return sorted(specs) if not any(slug for _, slug, _ in specs) else specs


PREFETCH_AHEAD = 3  # partidas baixadas à frente da que está sendo gravada
FLUSH_SECONDS = 5  # progresso/heartbeat no banco no máximo a cada N s (cada gravação no Neon custa ~200 ms)


class Collector:
    def __init__(self, run):
        self.run = run
        self.coverage = {}
        self.progress = 0
        self.planned = 0  # recursos já anunciados em `run.total` e ainda não executados
        self._last_flush = 0.0

    def expect(self, count):
        """Anuncia quantos recursos a próxima etapa vai buscar, para a tela poder mostrar quanto falta."""
        if count > 0:
            self.run.total += count
            self.planned += count

    def flush(self, force=False):
        """Grava progresso, cobertura e heartbeat em UMA ida ao banco, no máximo a cada FLUSH_SECONDS."""
        now = time.monotonic()
        if not force and now - self._last_flush < FLUSH_SECONDS:
            return
        self._last_flush = now
        self.run.heartbeat_at = timezone.now()
        self.run.save(update_fields=["coverage", "heartbeat_at", "current", "total", "progress"])

    def record(self, category, state, detail=""):
        item = self.coverage.setdefault(category, {"collected": 0, "unavailable": 0, "detail": ""})
        item[state] = item.get(state, 0) + 1
        if detail:
            item["detail"] = str(detail)[:500]
        self.run.coverage = self.coverage
        self.flush()

    def resource(self, category, key, loader, kind):
        self.run.current = key
        if self.planned > 0:
            self.planned -= 1
        else:
            self.run.total += 1
        try:
            value = loader()
            row, _ = ApiCache.objects.update_or_create(cache_key=key, defaults={
                "kind": kind, "payload": value, "fetched_at": timezone.now(),
            })
            try:
                projected = project_cache(row)
                if projected:
                    self.record("catalogo", "collected", ", ".join(f"{key}: {count}" for key, count in projected.items()))
            except Exception as exc:
                self.record("catalogo", "unavailable", f"{key}: {exc}")
            self.record(category, "collected")
            return value
        except pages.PageBlocked:
            raise
        except pages.NotProvided as exc:
            self.record(category, "absent", exc)  # a fonte não tem o dado: não é falha nem deixa a coleta parcial
            return None
        except pages.Unavailable as exc:
            # Keep the last good cache untouched; unavailable is never an empty success.
            self.record(category, "unavailable", exc)
            return None
        finally:
            self.progress += 1
            self.run.progress = self.progress
            self.flush()

    def collect(self):
        lg = self.run.league
        t, s = lg.tournament_id, lg.season_id
        restricted = allowed_pairs() is not None
        if (t, s) == (17, 96668):
            from apps.catalog.premier_refresh import refresh_season
            summary = self.resource("calendario_e_resultados", "premier-official:96668", refresh_season, "official")
            if summary:
                self.record("partidas", "collected", f"380 partidas; {summary['finished']} resultados publicados; {summary['scheduled']} ainda sem resultado.")
                for warning in summary.get("warnings", []):
                    self.record("documentos_oficiais", "unavailable", warning)
        if restricted and getattr(settings, "SOFASCORE_JSON_ENABLED", False):
            return self.collect_json()
        if lg.source_url:
            pages.remember("tournament", t, lg.source_url)
        page = pages.tournament_page(t, s)
        self.resource("classificacao", f"standings:{t}:{s}", lambda: pages.present(page["props"], "standings"), "standings")
        self.resource("artilharia", f"topscorers:{t}:{s}", lambda: pages.present(page["props"], "topPlayers"), "topscorers")
        if not restricted:
            self.resource("mata_mata", f"cuptree:{t}:{s}", lambda: pages.present(page["props"], "cupTree", "cupTrees"), "standings")
        # Discovery is deliberately labelled partial: public pages do not expose all history.
        events = self.resource("partidas", f"fixtures:{t}:{s}", lambda: pages.discover_events(t, s), "fixtures") or []
        if not restricted:
            self.record("historico_completo", "unavailable", "O HTML não oferece paginação completa das temporadas. Jogos encontrados são uma cobertura parcial.")
        team_ids = {r["team"]["id"] for table in page["props"].get("standings", []) for r in table.get("rows", []) if r.get("team", {}).get("id")}
        player_ids = set()
        for event in events:
            eid = event["id"]
            if event.get("source") == "catalog" and not isinstance(eid, int):
                continue  # Official fixtures have catalog UUIDs, never fabricated provider IDs.
            for side in ("homeTeam", "awayTeam"):
                if event.get(side, {}).get("id"):
                    team_ids.add(event[side]["id"])
            previous = ApiCache.objects.filter(cache_key=f"postmatch:{eid}").first()
            if previous and previous.payload.get("complete"):
                for category, item in previous.payload.get("coverage", {}).items():
                    self.record(category, "collected" if item["collected"] else "unavailable", item.get("detail", ""))
                continue
            # Always refresh an old pre-match header when the newly discovered game is finished.
            ev = self.resource("detalhes_partidas", f"event:{eid}", lambda eid=eid: client.load_event(eid), "event")
            if not ev or ev.get("status", {}).get("type") != "finished":
                continue
            p = pages.event_page(eid)["props"]
            event_coverage = {}
            for category, key, names in (
                ("estatisticas", "event-stats", ("statistics",)),
                ("escalacoes", "event-lineups", ("lineups",)),
                ("incidentes", "event-incidents", ("incidents",)),
                ("finalizacoes", "event-shotmap", ("shotmap", "shots")),
                ("mapas_calor", "event-heatmap", ("heatmap", "heatmaps")),
                ("posicoes_medias", "event-positions", ("averagePositions",)),
                ("momentum", "event-graph", ("graph",)),
                ("confrontos", "h2h", ("h2h",)),
            ):
                value = self.resource(category, f"{key}:{eid}", lambda names=names: pages.present(p, *names), "event")
                event_coverage[category] = {"collected": int(value is not None), "detail": "Disponível no HTML." if value is not None else "Ausente do HTML público."}
            # A second settled read is required. Missing resources remain visible as unavailable.
            finished_cache = ApiCache.objects.filter(cache_key=f"postmatch:{eid}").first()
            first_seen = (finished_cache.payload.get("first_seen") if finished_cache else None) or timezone.now().isoformat()
            complete = timezone.now() >= parse_datetime(first_seen) + timedelta(hours=24)
            ApiCache.objects.update_or_create(cache_key=f"postmatch:{eid}", defaults={
                "kind": "postmatch", "payload": {"first_seen": first_seen, "complete": complete, "coverage": event_coverage}, "fetched_at": timezone.now(),
            })
        for tid in sorted(team_ids):
            if restricted and ApiCache.objects.filter(cache_key=f"team-players:{tid}", fetched_at__gte=timezone.now() - timedelta(hours=24)).exists():
                continue
            self.resource("times", f"team:{tid}", lambda tid=tid: client.load_team(tid), "team")
            roster = self.resource("elencos", f"team-players:{tid}", lambda tid=tid: client.load_team_players(tid), "team") or []
            try:
                tp = pages.team_page(tid)["props"]
            except pages.PageBlocked:
                raise
            except pages.Unavailable:
                tp = {}
            for category, key, names in (
                ("transferencias_times", "team-transfers", ("teamTransfers",)),
                ("titulos", "team-achievements", ("teamAchievements",)),
            ):
                if not restricted:
                    self.resource(category, f"{key}:{tid}", lambda names=names, tp=tp: pages.present(tp, *names), "team")
            for item in roster:
                if item.get("player", {}).get("id"):
                    player_ids.add(item["player"]["id"])
        for pid in sorted(player_ids):
            if restricted and ApiCache.objects.filter(cache_key=f"player:{pid}", fetched_at__gte=timezone.now() - timedelta(days=7)).exists():
                continue
            self.resource("jogadores", f"player:{pid}", lambda pid=pid: client.load_player(pid), "player")
            if restricted:
                continue
            try:
                pp = pages.read_page(pages.lookup_url("player", pid))["props"]
            except pages.PageBlocked:
                raise
            except pages.Unavailable:
                pp = {}
            for category, key, names in (
                ("transferencias_jogadores", "player-transfers", ("transfers",)),
                ("resumo_anual_jogadores", "player-summary", ("lastYearSummary",)),
            ):
                self.resource(category, f"{key}:{pid}", lambda names=names, pp=pp: pages.present(pp, *names), "player")
        # Full props are retained for every page, including transfers, trophies,
        # venue, manager, season summaries and fields not yet rendered by the site.
        self.record("paginas_completas", "collected", "Todo o conteúdo estruturado de cada página consultada foi preservado.")

    def collect_json(self):
        """No browser dependency; every request is scoped and rate limited."""
        from apps.catalog import models as catalog
        from .json_client import read
        now = timezone.now()
        t, s = self.run.league.tournament_id, self.run.league.season_id
        self.expect(2)  # classificação + artilharia
        self.resource("classificacao", f"standings:{t}:{s}", lambda: client.load_standings(t, s), "standings")
        # Refresh the summary before traversing the calendar: an interrupted
        # round discovery must not leave the scorer ranking weeks behind.
        self.resource("artilharia", f"topscorers:{t}:{s}", lambda: client.load_top_scorers(t, s), "topscorers")
        # Discover all provider IDs through the 38 rounds, once per day.
        discovered = ApiCache.objects.filter(cache_key=f"json-calendar:{t}:{s}", fetched_at__gte=now - timedelta(days=1)).first()
        if not discovered or catalog.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s, sofascore_id__isnull=True).exists():
            self.expect(1)
            info = self.resource("rodadas", f"rounds:{t}:{s}", lambda: client.load_rounds_info(t, s), "rounds")
            rounds = round_specs((info or {}).get("rounds", []))
            if not rounds:
                raise pages.Unavailable("A fonte não informou as rodadas desta temporada; o calendário não foi presumido.")
            self.expect(len(rounds))
            for round_number, slug, prefix in rounds:
                key = f"json-round:{t}:{s}:{round_number}" + (f":{slug}" if slug else "")
                self.resource("rodadas", key, lambda r=round_number, sl=slug, pf=prefix: self.save_round(r, sl, pf), "fixtures")
            ApiCache.objects.update_or_create(cache_key=f"json-calendar:{t}:{s}", defaults={"kind": "official", "payload": {}, "fetched_at": timezone.now()})
        rounds_row = ApiCache.objects.filter(cache_key=f"rounds:{t}:{s}").first()
        if any(r.get("slug") for r in ((rounds_row.payload if rounds_row else {}) or {}).get("rounds", [])):
            self.expect(1)  # chave de mata-mata (copas e fases eliminatórias)
            self.resource("mata_mata", f"cuptrees:{t}:{s}", lambda: client.load_cuptrees(t, s), "cuptrees")
        matches = catalog.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s, sofascore_id__isnull=False).order_by("-date")
        reviewed_all = {row.cache_key: row for row in ApiCache.objects.filter(cache_key__startswith="postmatch-json:")}
        todo = []
        for match in matches:
            if match.status == "scheduled" and match.date > now + timedelta(hours=3):
                continue
            reviewed = reviewed_all.get(f"postmatch-json:{match.sofascore_id}")
            if reviewed and (reviewed.payload.get("complete") or reviewed.fetched_at > now - timedelta(hours=24)):
                continue
            todo.append((match.sofascore_id, reviewed))
            planned_for_match = 1 + (6 if match.status == "finished" else 0)  # detalhes + 6 recursos de partida encerrada
            self.expect(planned_for_match)
        extras = (
            ("estatisticas", "event-stats", "statistics", lambda d: d.get("statistics")),
            ("escalacoes", "event-lineups", "lineups", lambda d: d),
            ("incidentes", "event-incidents", "incidents", lambda d: d.get("incidents")),
            ("finalizacoes", "event-extra", "shotmap", lambda d: d),
            ("posicoes_medias", "event-extra", "average-positions", lambda d: d),
            ("momentum", "event-extra", "graph/momentum", lambda d: d),
        )
        prefetch = MatchPrefetcher([suffix for _, _, suffix, _ in extras])
        try:
            for index, (eid, reviewed) in enumerate(todo):
                # Enquanto esta partida é gravada no banco, a thread já baixa a próxima (1 req/s mantido).
                prefetch.submit(eid)
                for ahead, _ in todo[index + 1:index + 1 + PREFETCH_AHEAD]:
                    prefetch.submit(ahead)
                got = prefetch.result(eid)
                event = self.resource("detalhes_partidas", f"event:{eid}", lambda got=got: got.replay("event"), "event")
                if not event or event.get("status", {}).get("type") != "finished":
                    continue
                collected = []
                for category, key, suffix, extract in extras:
                    cache_key = f"{key}:{eid}" + (f":{suffix}" if key == "event-extra" else "")
                    collected.append(self.resource(category, cache_key, lambda got=got, suffix=suffix, extract=extract: extract(got.replay(suffix)), "event") is not None)
                ApiCache.objects.update_or_create(cache_key=f"postmatch-json:{eid}", defaults={"kind": "postmatch", "payload": {"complete": bool(reviewed and all(collected)), "coverage": collected}, "fetched_at": timezone.now()})
        finally:
            prefetch.close()
        fresh = set(ApiCache.objects.filter(cache_key__startswith="team-players:", fetched_at__gte=now - timedelta(hours=24)).values_list("cache_key", flat=True))
        pending_teams = [tid for tid in sorted(team_ids(t, s) or []) if f"team-players:{tid}" not in fresh]
        self.expect(2 * len(pending_teams))
        for tid in pending_teams:
            self.resource("times", f"team:{tid}", lambda tid=tid: client.load_team(tid), "team")
            self.resource("elencos", f"team-players:{tid}", lambda tid=tid: client.load_team_players(tid), "team")

    def save_round(self, round_number, slug="", prefix=""):
        t, s = self.run.league.tournament_id, self.run.league.season_id
        events = client.load_round_events(t, s, round_number, slug, prefix)
        key = f"fixtures:{t}:{s}"
        previous = ApiCache.objects.filter(cache_key=key).first()
        merged = {e["id"]: e for e in previous.payload if e.get("id")} if previous else {}
        for event in events:
            if event.get("tournament", {}).get("uniqueTournament", {}).get("id") != t or event.get("season", {}).get("id") != s:
                raise pages.Unavailable("A rodada retornou partidas de outra competição/temporada.")
            merged[event["id"]] = event
        merged_payload = list(merged.values())
        if previous and previous.payload == merged_payload:
            # O calendário completo pode ter megabytes. Se só mudou a hora
            # da consulta, não reenvia o JSON inteiro ao banco remoto.
            ApiCache.objects.filter(pk=previous.pk).update(fetched_at=timezone.now())
        else:
            ApiCache.objects.update_or_create(cache_key=key, defaults={"kind": "fixtures", "payload": merged_payload, "fetched_at": timezone.now()})
        for event in events:
            row, _ = ApiCache.objects.update_or_create(cache_key=f"event:{event['id']}", defaults={"kind": "event", "payload": event, "fetched_at": timezone.now()})
            project_cache(row)
        return events


def process_next(league=None):
    """Processa a execução pendente mais antiga. Com `league`, só a dessa liga (filas em paralelo não se atropelam)."""
    pending = SyncRun.objects.filter(status="pending")
    if league is not None:
        pending = pending.filter(league=league)
    run = pending.select_related("league").order_by("created_at").first()
    if run is None:
        return False
    if not allows(run.league.tournament_id, run.league.season_id):
        run.status = "failed"
        run.error = "Campeonato/temporada fora das ligas selecionadas no admin."
        run.finished_at = timezone.now()
        run.save()
        return True
    now = timezone.now()
    if not SyncRun.objects.filter(pk=run.pk, status="pending").update(status="running", started_at=now, heartbeat_at=now):
        return True
    run.refresh_from_db()
    token = pages._scope.set({})
    collector = Collector(run)
    try:
        collector.collect()
        run.status = "partial" if any(c["unavailable"] for c in collector.coverage.values()) else "success"
    except pages.Unavailable as exc:
        run.status = "partial" if collector.progress else "failed"
        run.error = str(exc)
    except OperationalError:
        # Banco inacessível (rede/DNS): não é falha da coleta. Sobe para o comando, que espera e retoma.
        raise
    except Exception as exc:
        run.status = "failed"
        run.error = f"Falha interna: {type(exc).__name__}: {exc}"
    finally:
        scope = pages._scope.get() or {}
        # Raw pages can carry transfers and extra relationships that individual
        # loaders do not expose. Project even pages from an interrupted collection.
        import hashlib
        for url in scope:
            key = "page:" + hashlib.sha256(url.encode()).hexdigest()
            row = ApiCache.objects.filter(cache_key=key).first()
            if row:
                try:
                    projected = project_cache(row)
                    if projected:
                        collector.record("catalogo", "collected", ", ".join(f"{key}: {count}" for key, count in projected.items()))
                except Exception as exc:
                    collector.record("catalogo", "unavailable", f"{key}: {exc}")
                    if run.status == "success":
                        run.status = "partial"
        run.coverage = collector.coverage
        run.coverage["paginas"] = {"urls": list(scope)}
        pages._scope.reset(token)
        run.finished_at = timezone.now()
        run.current = ""
        run.save()
        lg = run.league
        lg.next_sync_at = next_daily_run(lg.sync_daily_time, timezone.now()) if lg.sync_daily_time else timezone.now() + timedelta(minutes=max(5, lg.sync_interval_minutes))
        lg.save(update_fields=["next_sync_at"])
    return True
