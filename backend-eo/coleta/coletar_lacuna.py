"""
COLETA FINITA DA LACUNA de UMA liga-temporada (no modo real, ESCREVE no banco: só rodar com autorização expressa, comando a comando).

O que faz (e só isto), usando o MESMO transporte e o MESMO código de gravação da coleta normal (`apps.sofascore`):
  1. 1 pedido: classificação.
  2. 1 + N pedidos: lista de rodadas e as N rodadas do calendário (atualiza placar e status dos jogos: agendado -> encerrado;
     traz as próximas partidas já agendadas). Grava `ApiCache` e faz upsert no catálogo (por `sofascore_id`: atualiza, não duplica).
  3. 7 pedidos por partida ENCERRADA que ainda NÃO tem leitura de detalhes (`postmatch-json:<id>` ausente): detalhe, estatísticas,
     escalações, incidentes, finalizações, posições médias e momentum. Partidas já lidas antes NÃO são relidas.
O que NÃO faz: não coleta times/elencos/jogadores à parte, não relê partidas antigas, não baixa escudos nem fotos, não
altera `TrackedLeague` (nem `next_sync_at`), não mexe em configuração, não agenda nada, não roda em loop.

SALVAGUARDAS (modo real):
  * DIÁRIO write-ahead (`coleta/diario.py`): toda escrita é registrada em `coleta/diarios/<slug>_<hora>.jsonl` ANTES de ser feita
    (tabela, id, valores antigos e novos). Reversão: `coleta/reverter.py`.
  * Exige a cópia local pré-coleta (`coleta/backup_pre_coleta_20261124/MANIFESTO.json`), a confirmação do banco
    (`--banco-esperado entreodds` = nome do banco conectado) e ausência de concorrência (nenhuma execução pendente/em andamento
    da liga, nenhuma escrita de outro processo nos últimos 1 min (era 10; reduzido a pedido do usuário em 24/11/2026), sem trava local); rechecagem a cada 50 pedidos.
  * Teto de pedidos e de tempo (contados também nos pedidos adiantados pela thread de prefetch). Teto atingido: para limpo
    (status 'partial'); o que já foi gravado fica.
  * 403/429 (ou bloqueio recente registrado): PARA na hora, sem nova tentativa, e sai com código 3.
  * Só roda para ligas da lista aprovada (`coleta/ligas_aprovadas.json`), ativas e dentro do escopo.
  * Cada pedido HTTP é registrado em `coleta/logs/<slug>_<hora>.jsonl`.
--dry-run: NÃO faz nenhum pedido HTTP e NÃO escreve nada (sessão READ ONLY); roda todas as checagens e imprime a sequência exata
de pedidos que o modo real faria, o total e a comparação com os tetos.
Uso: python coleta\\coletar_lacuna.py --liga <slug> --max-requests N --max-minutes M [--dry-run] [--banco-esperado entreodds]
"""
import argparse
import json
import math
import os
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402
from django.utils import timezone as djtz  # noqa: E402

from apps.catalog import models as catalog  # noqa: E402
from apps.sofascore import client, json_client, public_pages as pages, ratelimit, scope, sync  # noqa: E402
from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague  # noqa: E402
from coleta import diario as diario_mod, guarda_ddl  # noqa: E402

BACKUP = PASTA / "backup_pre_coleta_20261124" / "MANIFESTO.json"
TRAVA = PASTA / ".coleta.lock"
EXTRAS = (
    ("estatisticas", "event-stats", "statistics", lambda d: d.get("statistics")),
    ("escalacoes", "event-lineups", "lineups", lambda d: d),
    ("incidentes", "event-incidents", "incidents", lambda d: d.get("incidents")),
    ("finalizacoes", "event-extra", "shotmap", lambda d: d),
    ("posicoes_medias", "event-extra", "average-positions", lambda d: d),
    ("momentum", "event-extra", "graph/momentum", lambda d: d),
)


class LimiteDePedidos(pages.PageBlocked):
    """Teto do plano ou concorrência: sobe como bloqueio para parar tudo (sem contar como bloqueio da fonte)."""


class Orcamento:
    def __init__(self, max_requests, max_minutes, log_path, liga, run_pk=None):
        self.max_requests, self.prazo = max_requests, time.monotonic() + max_minutes * 60
        self.n, self.lock, self.log_path, self.bloqueio = 0, threading.Lock(), log_path, False
        self.liga, self.run_pk = liga, run_pk
        self.pausa_lote, self.pedidos_por_lote = 0, 50

    def registrar(self, path, resultado):
        with self.lock, self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": datetime.now(timezone.utc).isoformat(), "path": path, "resultado": resultado}) + "\n")

    def concorrencia(self):
        """True se outra execução da liga apareceu (rechecagem periódica)."""
        return SyncRun.objects.filter(league=self.liga, status__in=["pending", "running"]).exclude(pk=self.run_pk).exists()


def instalar_contador(orc):
    original = json_client.read

    def lida(path, params=None):
        with orc.lock:
            if orc.bloqueio:
                raise LimiteDePedidos("Bloqueio já ocorreu neste processo: nenhum pedido novo.")
            if orc.n >= orc.max_requests:
                raise LimiteDePedidos(f"Teto de {orc.max_requests} pedidos atingido.")
            if time.monotonic() > orc.prazo:
                raise LimiteDePedidos("Teto de tempo atingido.")
            orc.n += 1
            conferir = orc.n % 50 == 0
        if conferir and orc.run_pk and orc.concorrencia():
            orc.bloqueio = True
            raise LimiteDePedidos("Concorrência detectada: outra execução desta liga apareceu. Parando.")
        if orc.pausa_lote and orc.n > 1 and (orc.n - 1) % orc.pedidos_por_lote == 0:
            orc.registrar(path, f"PAUSA periódica: {orc.pausa_lote:g}s após {orc.n - 1} pedidos")
            time.sleep(orc.pausa_lote)
        if getattr(orc, "pausa", 0):
            import random
            time.sleep(orc.pausa * random.uniform(0.75, 1.25))
        if time.monotonic() > orc.prazo:
            raise LimiteDePedidos("Teto de tempo atingido durante a pausa; nenhum pedido enviado.")
        try:
            dados = original(path, params)
            orc.registrar(path, "ok")
            return dados
        except pages.PageBlocked as exc:
            orc.bloqueio = True
            orc.registrar(path, f"BLOQUEIO: {exc}")
            raise
        except Exception as exc:
            orc.registrar(path, f"{type(exc).__name__}: {str(exc)[:120]}")
            raise

    json_client.read = lida


def partidas_a_ler(t, s):
    """Encerradas SEM leitura de detalhes (`postmatch-json:` ausente), mais recentes primeiro."""
    lidas = set(ApiCache.objects.filter(cache_key__startswith="postmatch-json:").values_list("cache_key", flat=True))
    qs = catalog.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s, sofascore_id__isnull=False,
                                      status="finished").order_by("-date")
    return [m.sofascore_id for m in qs if f"postmatch-json:{m.sofascore_id}" not in lidas]


RELATORIO = {"protegidas": []}   # partidas NÃO gravadas pela regra de proteção (com o motivo)


def avaliar_protecao(eid, incidentes, escalacoes):
    """REGRA DE PROTEÇÃO (H18): a projeção normal apaga e recria MatchEvent/PlayerMatchStat da partida. Se a nova leitura traz MENOS
    eventos ou jogadores do que já existem no banco para a partida, devolve o motivo (a partida NÃO deve ser gravada); senão None.
    Só LÊ o banco. Contagem do novo = mesma regra de validade da projeção (conservadora: na dúvida, protege)."""
    motivos = []
    existentes_ev = catalog.MatchEvent.objects.filter(match__sofascore_id=eid, source_key__startswith=f"sofascore:{eid}:incident:").count()
    if existentes_ev and isinstance(incidentes, list):
        validos = set()
        for raw in incidentes:
            if not isinstance(raw, dict):
                continue
            tipo = raw.get("incidentType")
            if tipo not in ("goal", "card", "substitution") or not isinstance(raw.get("isHome"), bool) or raw.get("time", -1) < 0:
                continue
            validos.add(raw.get("id") or json.dumps([tipo, raw.get("incidentClass"), raw.get("time"), raw.get("addedTime"), raw.get("isHome"),
                                                     (raw.get("player") or raw.get("playerIn") or {}).get("id") or raw.get("playerName")], default=str))
        if len(validos) < existentes_ev:
            motivos.append(f"eventos: leitura nova traz {len(validos)} < {existentes_ev} existentes")
    existentes_j = catalog.PlayerMatchStat.objects.filter(match__sofascore_id=eid, source_key__startswith=f"sofascore:{eid}:player:").count()
    if existentes_j and isinstance(escalacoes, dict):
        ids = {(r.get("player") or {}).get("id") for lado in ("home", "away") for r in (escalacoes.get(lado) or {}).get("players", [])
               if isinstance(r, dict)} - {None}
        if len(ids) < existentes_j:
            motivos.append(f"estatísticas de jogador: leitura nova traz {len(ids)} < {existentes_j} existentes")
    return "; ".join(motivos) or None


def ler_partida(c, eid, got):
    """Lê/grava os detalhes de UMA partida, salvo se a regra de proteção mandar pular (nada é gravado nem apagado para ela)."""
    try:
        motivo = avaliar_protecao(eid, EXTRAS[2][3](got.replay("incidents")), got.replay("lineups"))
    except Exception:
        motivo = None   # erro/ausência de algum recurso: segue o caminho normal (o coletor trata e registra)
    if motivo:
        RELATORIO["protegidas"].append({"sofascore_id": eid, "motivo": motivo})
        diario = diario_mod.ATIVO
        if diario:
            diario.escrever({"op": "partida_protegida", "sofascore_id": eid, "motivo": motivo})
        return
    evento = c.resource("detalhes_partidas", f"event:{eid}", lambda: got.replay("event"), "event")
    if not evento or evento.get("status", {}).get("type") != "finished":
        return
    coletados = []
    for categoria, chave, sufixo, extrair in EXTRAS:
        ck = f"{chave}:{eid}" + (f":{sufixo}" if chave == "event-extra" else "")
        coletados.append(c.resource(categoria, ck, lambda sufixo=sufixo, extrair=extrair: extrair(got.replay(sufixo)), "event") is not None)
    ApiCache.objects.update_or_create(cache_key=f"postmatch-json:{eid}", defaults={
        "kind": "postmatch", "payload": {"complete": False, "coverage": coletados}, "fetched_at": djtz.now()})


def calendario_salvo(liga):
    """Só reutiliza calendário completo de ano anterior, já coletado no banco."""
    label = liga.season_label
    if len(label) != 4 or not label.isdigit() or int(label) >= djtz.now().year:
        raise pages.Unavailable("Reuso de calendário exige uma temporada anual de ano anterior.")
    t, s = liga.tournament_id, liga.season_id
    row = ApiCache.objects.filter(cache_key=f"rounds:{t}:{s}").first()
    rodadas = sync.round_specs(((row.payload if row else {}) or {}).get("rounds", []))
    keys = {f"json-round:{t}:{s}:{n}" + (f":{slug}" if slug else "") for n, slug, prefixo in rodadas}
    saved = set(ApiCache.objects.filter(cache_key__in=keys).values_list("cache_key", flat=True))
    if not rodadas or saved != keys:
        raise pages.Unavailable("Calendário salvo incompleto: retomada somente de detalhes recusada.")
    return rodadas


def atualizar_calendario(c):
    t, s = c.run.league.tournament_id, c.run.league.season_id
    c.expect(1)
    c.resource("classificacao", f"standings:{t}:{s}", lambda: client.load_standings(t, s), "standings")
    c.expect(1)
    info = c.resource("rodadas", f"rounds:{t}:{s}", lambda: client.load_rounds_info(t, s), "rounds")
    rodadas = sync.round_specs((info or {}).get("rounds", []))
    if not rodadas:
        raise pages.Unavailable("A fonte não informou as rodadas desta temporada; o calendário não foi presumido.")
    c.expect(len(rodadas))
    for numero, slug, prefixo in rodadas:
        chave = f"json-round:{t}:{s}:{numero}" + (f":{slug}" if slug else "")
        c.resource("rodadas", chave, lambda r=numero, sl=slug, pf=prefixo: c.save_round(r, sl, pf), "fixtures")
    return rodadas


def coletar(c: "sync.Collector", usar_calendario_salvo=False) -> dict:
    t, s = c.run.league.tournament_id, c.run.league.season_id
    rodadas = calendario_salvo(c.run.league) if usar_calendario_salvo else atualizar_calendario(c)
    todo = partidas_a_ler(t, s)   # DEPOIS do calendário: inclui as que acabaram de virar 'encerradas'
    for _ in todo:
        c.expect(7)
    prefetch = sync.MatchPrefetcher([suf for _, _, suf, _ in EXTRAS])
    try:
        for i, eid in enumerate(todo):
            prefetch.submit(eid)
            for adiante in todo[i + 1:i + 1 + sync.PREFETCH_AHEAD]:
                prefetch.submit(adiante)
            ler_partida(c, eid, prefetch.result(eid))
    finally:
        prefetch.close()
    return {"rodadas": len(rodadas), "partidas_lidas": len(todo) - len(RELATORIO["protegidas"]), "partidas_protegidas": len(RELATORIO["protegidas"])}


def relatorio_final(liga, inicio):
    """Itens 2 e 3 do relatório do piloto (somente leitura): partidas protegidas, finished_at assumido, adiadas ainda 'agendadas'."""
    t, s = liga.tournament_id, liga.season_id
    ms = catalog.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s)
    # finished_at >= início da coleta => o pipeline usou a hora da coleta (fonte sem endTimestamp): "horário de fim desconhecido"
    assumido = list(ms.filter(status="finished", finished_at__gte=inicio).values_list("sofascore_id", flat=True))
    vencidas = ms.exclude(status="finished").filter(date__lt=djtz.now())
    tipos = {}
    for sid in vencidas.values_list("sofascore_id", flat=True):
        ev = ApiCache.objects.filter(cache_key=f"event:{sid}").values_list("payload", flat=True).first()
        tipo = ((ev or {}).get("status") or {}).get("type") if isinstance(ev, dict) else None
        tipos[tipo or "sem_leitura_de_detalhe"] = tipos.get(tipo or "sem_leitura_de_detalhe", 0) + 1
    return {"partidas_protegidas": RELATORIO["protegidas"], "finished_at_assumido_pela_hora_da_coleta": assumido,
            "agendadas_com_data_passada_apos_coleta": vencidas.count(), "agendadas_vencidas_por_status_da_fonte": tipos}


def checagens(liga, banco_esperado, exigir_backup=True):
    """Pré-checagens comuns. Devolve a lista de problemas (vazia = ok)."""
    problemas = []
    with connection.cursor() as cur:
        cur.execute("select current_database()")
        banco = cur.fetchone()[0]
    print(f"Banco conectado: {banco!r} (esperado: {banco_esperado!r})")
    if banco_esperado and banco != banco_esperado:
        problemas.append(f"banco conectado ({banco!r}) diferente do esperado ({banco_esperado!r})")
    if exigir_backup and not BACKUP.exists():
        problemas.append(f"cópia local pré-coleta ausente: {BACKUP}")
    if ratelimit.shared_block_until():
        problemas.append("há bloqueio recente registrado")
    if not scope.allows(liga.tournament_id, liga.season_id):
        problemas.append("liga fora do escopo")
    if SyncRun.objects.filter(league=liga, status__in=["pending", "running"]).exists():
        problemas.append("já existe execução pendente/em andamento desta liga")
    ultimo = ApiCache.objects.order_by("-fetched_at").values_list("fetched_at", flat=True).first()
    if ultimo and ultimo > djtz.now() - timedelta(minutes=1):
        problemas.append(f"houve escrita em ApiCache nos último 1 min ({ultimo.isoformat()}): outro processo ativo?")
    if TRAVA.exists():
        problemas.append(f"trava local existe ({TRAVA}): outra coleta em andamento neste computador?")
    return problemas


def dry_run(liga, a):
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    t, s = liga.tournament_id, liga.season_id
    print(f"=== SIMULAÇÃO (dry-run): {liga.name} {liga.season_label} [{liga.slug}] — NENHUM pedido HTTP, NENHUMA escrita ===")
    problemas = checagens(liga, a.banco_esperado, exigir_backup=False)
    rr = ApiCache.objects.filter(cache_key=f"rounds:{t}:{s}").first()
    rodadas = sync.round_specs(((rr.payload if rr else {}) or {}).get("rounds", []))
    todo = partidas_a_ler(t, s)
    seq = [f"/unique-tournament/{t}/season/{s}/standings/total", f"/unique-tournament/{t}/season/{s}/rounds"]
    seq += [f"/unique-tournament/{t}/season/{s}/events/round/{n}" + (f"/slug/{sl}" if sl else "") + (f"/prefix/{pf}" if pf else "") for n, sl, pf in rodadas]
    n_antes_partidas = len(seq)
    pend_hoje = catalog.Match.objects.filter(competition__sofascore_id=t, season__sofascore_id=s).exclude(status="finished").filter(date__lt=djtz.now()).count()
    print(f"Rodadas conhecidas: {len(rodadas)} | agendadas com data passada hoje: {pend_hoje} | encerradas sem leitura de detalhes hoje: {len(todo)}")
    print("Obs.: o calendário atualiza os status; as agendadas que viram encerradas ENTRAM na lista de leitura depois (cada uma = 7 pedidos).")
    print("\nSequência EXATA dos primeiros pedidos:")
    for i, p in enumerate(seq[:6], 1):
        print(f"  {i:3d}. {p}")
    print("  ...", f"({len(rodadas)} rodadas)")
    print(f"  Depois, por partida a ler (até {len(todo)} hoje; até {len(todo) + pend_hoje} se todas as agendadas vencidas viraram encerradas):")
    for eid in todo[:2]:
        print(f"    /event/{eid}  +  /event/{eid}/" + "  +  /event/{id}/".join(["statistics", "lineups", "incidents", "shotmap", "average-positions", "graph/momentum"]).replace("{id}", str(eid)))
    base = n_antes_partidas
    minimo, maximo = base + 7 * len(todo), base + 7 * (len(todo) + pend_hoje)
    print(f"\nPedidos: calendário+classificação = {base}; total entre {minimo} (só as já encerradas) e {maximo} (todas as pendentes encerradas).")
    print(f"Teto informado: {a.max_requests} pedidos / {a.max_minutes} min. Tempo mínimo a 1 pedido/s: ~{maximo / 60:.1f} min.")
    if a.max_requests < maximo:
        print(f"ATENÇÃO: o teto ({a.max_requests}) é MENOR que o pior caso ({maximo}); se for atingido, a execução para limpa (parcial).")
    print("\nEscritas previstas no modo real (todas diarizadas ANTES): ApiCache (rounds, standings, json-round, fixtures, event, event-*, postmatch-json),")
    print("catálogo (Match/Team/Season/Competition/Player/PlayerSeason/PlayerMatchStat/MatchEvent por upsert), CatalogImportState e 1 SyncRun.")
    print("Checagens:", "TUDO OK" if not problemas else "PROBLEMAS: " + "; ".join(problemas))
    return 0 if not problemas else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--liga", required=True, help="slug da TrackedLeague")
    ap.add_argument("--max-requests", type=int, required=True)
    ap.add_argument("--max-minutes", type=int, required=True)
    ap.add_argument("--pausa", type=float, default=0.0, help="pausa média EXTRA (s) antes de cada pedido, com variação de ±25%% (ritmo mais lento após um bloqueio)")
    ap.add_argument("--pausa-lote", type=float, default=0, help="pausa extra (s) entre blocos de pedidos")
    ap.add_argument("--pedidos-por-lote", type=int, default=50)
    ap.add_argument("--usar-calendario-salvo", action="store_true", help="retoma só detalhes de ano anterior; exige todas as rodadas já salvas")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--banco-esperado", default=None, help="nome do banco que deve estar conectado (obrigatório no modo real)")
    a = ap.parse_args()
    if not all(math.isfinite(v) for v in (a.pausa, a.pausa_lote)) or min(a.pausa, a.pausa_lote) < 0 or min(a.pedidos_por_lote, a.max_requests, a.max_minutes) <= 0:
        ap.error("Pausas devem ser finitas e não negativas; tetos e pedidos por lote devem ser positivos.")
    aprovadas = json.loads((PASTA / "ligas_aprovadas.json").read_text(encoding="utf-8"))["slugs"]
    if a.liga not in aprovadas:
        raise SystemExit(f"'{a.liga}' não está em ligas_aprovadas.json: nada feito.")
    liga = TrackedLeague.objects.get(slug=a.liga)
    if a.usar_calendario_salvo:
        calendario_salvo(liga)  # valida antes de criar execução ou escrever dados
    guarda_ddl.instalar()
    if a.dry_run:
        sys.exit(dry_run(liga, a))
    if not a.banco_esperado:
        raise SystemExit("Modo real exige --banco-esperado <nome do banco>: nada feito.")
    problemas = checagens(liga, a.banco_esperado)
    if problemas:
        raise SystemExit("PRÉ-CHECAGENS FALHARAM, nada feito: " + "; ".join(problemas))
    agora_s = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%MZ")
    for pasta in ("logs", "diarios"):
        (PASTA / pasta).mkdir(exist_ok=True)
    log = PASTA / "logs" / f"{a.liga}_{agora_s}.jsonl"
    fd = os.open(TRAVA, os.O_CREAT | os.O_EXCL | os.O_WRONLY)   # falha se outra coleta tiver criado a trava
    os.write(fd, f"{a.liga} {agora_s}".encode())
    os.close(fd)
    guarda_ddl.instalar()   # nenhum comando fora de DML chega ao banco
    inicio = djtz.now()
    dia = diario_mod.Diario(PASTA / "diarios" / f"{a.liga}_{agora_s}.jsonl", {"liga": a.liga, "tetos": [a.max_requests, a.max_minutes]})
    codigo = 0
    try:
        diario_mod.instalar(dia)            # a partir daqui, TODA escrita é diarizada antes de acontecer
        run = sync.enqueue(liga)
        if run.status != "pending":
            raise SystemExit(f"Já existe execução {run.status} para esta liga: nada feito.")
        orc = Orcamento(a.max_requests, a.max_minutes, log, liga, run.pk)
        orc.pausa = a.pausa
        orc.pausa_lote, orc.pedidos_por_lote = a.pausa_lote, a.pedidos_por_lote
        instalar_contador(orc)
        agora = djtz.now()
        run.status, run.started_at, run.heartbeat_at = "running", agora, agora
        run.save(update_fields=["status", "started_at", "heartbeat_at"])
        c = sync.Collector(run)
        resumo, erro = {}, ""
        try:
            resumo = coletar(c, usar_calendario_salvo=a.usar_calendario_salvo)
            run.status = "partial" if any(v["unavailable"] for v in c.coverage.values()) else "success"
        except LimiteDePedidos as exc:
            run.status, erro, codigo = "partial", f"Parado pelo plano: {exc}", (3 if orc.bloqueio else 0)
        except pages.PageBlocked as exc:
            run.status, erro, codigo = "partial", str(exc), 3
        except pages.Unavailable as exc:
            run.status, erro = ("partial" if c.progress else "failed"), str(exc)
        except Exception as exc:  # qualquer outra coisa: registra e para
            run.status, erro, codigo = "failed", f"Falha interna: {type(exc).__name__}: {exc}", 2
        finally:
            run.error, run.coverage, run.finished_at, run.current = erro, c.coverage, djtz.now(), ""
            run.save()
        extra = relatorio_final(liga, inicio)
        dia.escrever({"op": "relatorio", **extra})
        saida = {"liga": a.liga, "status": run.status, "pedidos_http": orc.n, "resumo": resumo, "erro": erro,
                 "cobertura": c.coverage, "log": str(log), "diario": str(dia.caminho), **extra}
        (PASTA / "diarios" / f"{a.liga}_{agora_s}_relatorio.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        print(json.dumps(saida, ensure_ascii=False, indent=1, default=str))
    finally:
        diario_mod.desinstalar()
        dia.fechar()
        TRAVA.unlink(missing_ok=True)
    sys.exit(codigo)


if __name__ == "__main__":
    main()
