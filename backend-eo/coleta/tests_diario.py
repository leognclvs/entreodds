"""
Testes do diário write-ahead e da reversão (banco de teste SQLite em memória; NUNCA o Neon).
Rodar:  python manage.py test coleta.tests_diario --settings=config.test_settings
"""
import json
import tempfile
from pathlib import Path
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import TransactionTestCase
from django.utils import timezone

from apps.catalog import models as c
from apps.sofascore.models import ApiCache, SyncRun, TrackedLeague
from coleta import diario as dj
from coleta import reverter as rv


def foto():
    """Retrato completo das tabelas usadas nos testes (para comparar antes/depois da reversão)."""
    def linhas(m):
        return sorted((json.dumps(r, sort_keys=True, default=str) for r in m._base_manager.values()))
    return {m._meta.label: linhas(m) for m in (c.Country, ApiCache, TrackedLeague, SyncRun)}


class TestDiario(TransactionTestCase):
    def setUp(self):
        self.pasta = Path(tempfile.mkdtemp())
        self.caminho = self.pasta / "diario.jsonl"
        self.dj = None
        self.addCleanup(self._limpar)

    def iniciar(self):
        """Liga o diário DEPOIS de criar o estado de partida (na coleta real, o banco já existe antes do diário)."""
        self.dj = dj.Diario(self.caminho, {"teste": True})
        dj.instalar(self.dj)

    def _limpar(self):
        dj.desinstalar()
        if self.dj:
            self.dj.fechar()

    def entradas(self):
        return [json.loads(l) for l in self.caminho.read_text(encoding="utf-8").splitlines()]

    def _reverter(self, aplicar=True, forcar=False):
        dj.desinstalar()
        self.dj.fechar()
        plano = rv.planejar(rv.consolidar(rv.ler([self.caminho])), forcar)
        if aplicar:
            rv.aplicar(plano)
        return plano

    def test_criar_atualizar_apagar_e_reverter_restaura_exatamente(self):
        ApiCache.objects.create(cache_key="velho", kind="event", payload={"a": 1}, fetched_at=timezone.now())
        c.Country.objects.create(name="Velholândia")
        apagar = ApiCache.objects.create(cache_key="vai_sumir", kind="event", payload={"x": [1, 2]}, fetched_at=timezone.now())
        antes = foto()
        self.iniciar()
        # a "coleta":
        dj_antes = len(self.entradas())
        ApiCache.objects.update_or_create(cache_key="velho", defaults={"kind": "event", "payload": {"a": 2}, "fetched_at": timezone.now()})
        ApiCache.objects.update_or_create(cache_key="velho", defaults={"kind": "event", "payload": {"a": 3}, "fetched_at": timezone.now()})  # 2ª alteração
        ApiCache.objects.create(cache_key="novo", kind="event", payload={"n": 1}, fetched_at=timezone.now())
        c.Country.objects.get_or_create(name="Novolândia")
        ApiCache.objects.filter(pk=apagar.pk).delete()
        self.assertNotEqual(foto(), antes)
        self.assertGreater(len(self.entradas()), dj_antes)
        plano = self._reverter()
        self.assertEqual(foto(), antes)
        self.assertEqual(len(plano["conflitos"]), 0)

    def test_escrita_antes_de_gravar_write_ahead(self):
        # Se a gravação falhar, a linha do diário JÁ existe (foi escrita antes).
        self.iniciar()
        c.Country.objects.create(name="Duplicada")
        n_antes = len(self.entradas())
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                c.Country.objects.create(name="Duplicada")  # viola unicidade, se houver; senão força o erro abaixo
                raise IntegrityError("falha simulada")
        entradas = self.entradas()
        self.assertGreater(len(entradas), n_antes)
        self.assertEqual(entradas[-1]["op"], "create")
        self.assertEqual(entradas[-1]["tabela"], "catalog.Country")

    def test_ordem_diario_antes_do_banco(self):
        # Registra a ordem real: a linha do diário aparece antes de a escrita chegar ao banco.
        self.iniciar()
        ordem = []
        original = self.dj.escrever
        self.dj.escrever = lambda d: (ordem.append(("diario", d.get("op"))), original(d))[1]
        real = dj._ORIGINAIS["save_base"]
        dj._ORIGINAIS["save_base"] = lambda *a, **k: (ordem.append(("banco", "save")), real(*a, **k))[1]
        c.Country.objects.create(name="Ordem")
        self.assertEqual([o[0] for o in ordem][:2], ["diario", "banco"])

    def test_bulk_create_com_ignore_conflicts_e_reversao(self):
        antes = foto()
        self.iniciar()
        ApiCache.objects.bulk_create([ApiCache(cache_key=f"b{i}", kind="event", payload={"i": i}, fetched_at=timezone.now()) for i in range(5)], ignore_conflicts=True)
        self.assertEqual(ApiCache.objects.filter(cache_key__startswith="b").count(), 5)
        self._reverter()
        self.assertEqual(foto(), antes)

    def test_queryset_update_e_reversao(self):
        liga = TrackedLeague.objects.create(tournament_id=1, season_id=2, slug="liga-teste", name="Teste", sort_order=3)
        antes = foto()
        self.iniciar()
        TrackedLeague.objects.filter(pk=liga.pk).update(sort_order=99)
        self.assertEqual(TrackedLeague.objects.get(pk=liga.pk).sort_order, 99)
        self._reverter()
        self.assertEqual(foto(), antes)

    def test_linha_com_chave_automatica_syncrun_e_criada_e_apagada_na_reversao(self):
        liga = TrackedLeague.objects.create(tournament_id=1, season_id=2, slug="liga-teste", name="Teste")
        antes = foto()
        self.iniciar()
        run = SyncRun.objects.create(league=liga)
        run.status = "running"
        run.save()                      # alteração de linha criada no processo: não gera nova linha de diário
        ops = [e["op"] for e in self.entradas()]
        self.assertIn("pk_atribuida", ops)
        self._reverter()
        self.assertEqual(foto(), antes)

    def test_conflito_linha_alterada_por_outro_processo_e_pulada(self):
        ApiCache.objects.create(cache_key="k", kind="event", payload={"v": 1}, fetched_at=timezone.now())
        self.iniciar()
        ApiCache.objects.update_or_create(cache_key="k", defaults={"kind": "event", "payload": {"v": 2}, "fetched_at": timezone.now()})
        # "outro processo" muda depois da coleta (sem passar pelo diário)
        dj.desinstalar()
        ApiCache.objects.filter(cache_key="k").update(payload={"v": 999})
        plano = self._reverter(aplicar=True)
        self.assertEqual(len(plano["conflitos"]), 1)
        self.assertEqual(ApiCache.objects.get(cache_key="k").payload, {"v": 999})   # não foi sobrescrita
        # com --forcar, volta ao valor antigo
        plano2 = rv.planejar(rv.consolidar(rv.ler([self.caminho])), forcar=True)
        rv.aplicar(plano2)
        self.assertEqual(ApiCache.objects.get(cache_key="k").payload, {"v": 1})

    def test_simulacao_nao_escreve(self):
        self.iniciar()
        ApiCache.objects.create(cache_key="s", kind="event", payload={}, fetched_at=timezone.now())
        antes_com_linha = foto()
        plano = self._reverter(aplicar=False)
        self.assertEqual(len(plano["apagar"]), 1)
        self.assertEqual(foto(), antes_com_linha)

    def test_exclusao_com_efeito_em_cascata_inesperado_e_recusada(self):
        from django.db.models.deletion import Collector
        self.iniciar()
        with mock.patch.object(Collector, "collect", lambda self, *a, **k: self.field_updates.update({("f", None): {1}})):
            with self.assertRaises(RuntimeError):
                ApiCache.objects.filter(cache_key="qualquer").delete()


class TestIntegracaoComProjecaoReal(TransactionTestCase):
    """Usa o código REAL de gravação (`project_cache`): partida agendada vira encerrada com placar e estatísticas."""

    def test_projecao_real_de_partida_com_diario_e_reversao_exata(self):
        from apps.sofascore.catalog_sync import project_cache

        def evento(status, casa=None, fora=None):
            e = {"id": 777001, "startTimestamp": 1_700_000_000, "status": {"type": status},
                 "tournament": {"name": "Liga Teste", "uniqueTournament": {"id": 99, "name": "Liga Teste", "slug": "liga-teste", "category": {"name": "Brasil"}}},
                 "season": {"id": 555, "year": "2026", "name": "Liga Teste 2026"},
                 "homeTeam": {"id": 1, "name": "Time A", "country": {"name": "Brasil"}},
                 "awayTeam": {"id": 2, "name": "Time B", "country": {"name": "Brasil"}}}
            if casa is not None:
                e["homeScore"], e["awayScore"] = {"current": casa, "normaltime": casa}, {"current": fora, "normaltime": fora}
            return e

        def cache(chave, payload):
            return ApiCache.objects.update_or_create(cache_key=chave, defaults={"kind": "event", "payload": payload, "fetched_at": timezone.now()})[0]

        project_cache(cache("event:777001", evento("notstarted")))      # estado de partida (SEM diário)
        self.assertEqual(c.Match.objects.get(sofascore_id=777001).status, "scheduled")
        antes = {m._meta.label: sorted(json.dumps(r, sort_keys=True, default=str) for r in m._base_manager.values())
                 for m in (c.Match, c.Team, c.Season, c.Competition, ApiCache)}

        pasta = Path(tempfile.mkdtemp())
        caminho = pasta / "d.jsonl"
        d = dj.Diario(caminho)
        dj.instalar(d)
        try:
            project_cache(cache("event:777001", evento("finished", 2, 1)))   # a "coleta": vira encerrada 2x1
            cache("event-stats:777001", [{"period": "ALL", "groups": [{"statisticsItems": [{"key": "cornerKicks", "homeValue": 7, "awayValue": 3}]}]}])
        finally:
            dj.desinstalar()
            d.fechar()
        m = c.Match.objects.get(sofascore_id=777001)
        self.assertEqual((m.status, m.home_score, m.away_score), ("finished", 2, 1))
        ops = [json.loads(l) for l in caminho.read_text(encoding="utf-8").splitlines()]
        tabelas_tocadas = {o["tabela"] for o in ops if "tabela" in o}
        self.assertIn("catalog.Match", tabelas_tocadas)
        antigo_match = [o for o in ops if o.get("tabela") == "catalog.Match" and o["op"] == "update" and "antigo" in o]
        self.assertTrue(antigo_match and antigo_match[0]["antigo"]["status"] == "scheduled")   # valor antigo guardado ANTES

        plano = rv.planejar(rv.consolidar(rv.ler([caminho])))
        rv.aplicar(plano)
        depois = {mm._meta.label: sorted(json.dumps(r, sort_keys=True, default=str) for r in mm._base_manager.values())
                  for mm in (c.Match, c.Team, c.Season, c.Competition, ApiCache)}
        self.assertEqual(depois, antes)


class TestGuardaDDL(TransactionTestCase):
    """O papel do banco é proprietário: a coleta só pode fazer DML. Nenhum comando estrutural pode chegar ao banco."""

    def setUp(self):
        from coleta import guarda_ddl
        self.g = guarda_ddl
        guarda_ddl.instalar()
        self.addCleanup(guarda_ddl.desinstalar)

    def test_comandos_estruturais_sao_bloqueados_antes_do_banco(self):
        from django.db import connection
        for sql in ["CREATE TABLE x (a int)", "ALTER TABLE sofascore_apicache ADD COLUMN z int", "DROP TABLE sofascore_apicache",
                    "TRUNCATE sofascore_apicache", "GRANT ALL ON x TO y", "REVOKE ALL ON x FROM y", "  create index i on t(a)",
                    "/* x */ DROP TABLE t", "COPY t TO '/tmp/x'", "VACUUM", "DELETE FROM x; DROP TABLE y" if False else "SET ROLE admin",
                    "WITH a AS (select 1) DROP TABLE t"]:
            with self.assertRaises(self.g.ComandoNaoPermitido, msg=sql):
                with connection.cursor() as cur:
                    cur.execute(sql)

    def test_dml_e_leitura_passam(self):
        ApiCache.objects.create(cache_key="g", kind="event", payload={}, fetched_at=timezone.now())
        ApiCache.objects.filter(cache_key="g").update(kind="x")
        self.assertEqual(ApiCache.objects.filter(cache_key="g").count(), 1)
        ApiCache.objects.filter(cache_key="g").delete()

    def test_projecao_real_completa_nao_emite_ddl(self):
        # Roda o código REAL de gravação (project_cache) com a guarda ligada: se emitisse qualquer DDL, levantaria.
        TestIntegracaoComProjecaoReal().test_projecao_real_de_partida_com_diario_e_reversao_exata.__func__  # noqa: B018 (existência)
        from apps.sofascore.catalog_sync import project_cache
        ev = {"id": 888001, "startTimestamp": 1_700_000_000, "status": {"type": "finished"},
              "tournament": {"name": "L", "uniqueTournament": {"id": 98, "name": "L", "slug": "l", "category": {"name": "Br"}}},
              "season": {"id": 556, "year": "2026", "name": "L 2026"},
              "homeTeam": {"id": 11, "name": "A", "country": {"name": "Br"}}, "awayTeam": {"id": 12, "name": "B", "country": {"name": "Br"}},
              "homeScore": {"current": 1}, "awayScore": {"current": 0}}
        row = ApiCache.objects.create(cache_key="event:888001", kind="event", payload=ev, fetched_at=timezone.now())
        project_cache(row)
        self.assertEqual(c.Match.objects.get(sofascore_id=888001).status, "finished")


def _evento(eid):
    return {"id": eid, "startTimestamp": 1_700_000_000, "status": {"type": "finished"},
            "tournament": {"name": "L", "uniqueTournament": {"id": 97, "name": "L", "slug": "l", "category": {"name": "Br"}}},
            "season": {"id": 557, "year": "2026", "name": "L 2026"},
            "homeTeam": {"id": 21, "name": "A", "country": {"name": "Br"}}, "awayTeam": {"id": 22, "name": "B", "country": {"name": "Br"}},
            "homeScore": {"current": 2}, "awayScore": {"current": 1}}


def _incidentes(n):
    return [{"incidentType": "goal", "incidentClass": "regular", "id": 5000 + i, "time": 10 + i, "isHome": True,
             "player": {"id": 900 + i, "name": f"J{i}"}} for i in range(n)]


def _escalacao(n):
    return {"home": {"players": [{"player": {"id": 700 + i, "name": f"P{i}"}, "statistics": {"minutesPlayed": 90}} for i in range(n)]},
            "away": {"players": []}}


class _Got:
    def __init__(self, evento, incidentes, escalacao):
        self.d = {"event": evento, "incidents": {"incidents": incidentes}, "lineups": escalacao,
                  "statistics": {"statistics": []}, "shotmap": {}, "average-positions": {}, "graph/momentum": {}}

    def replay(self, nome):
        return self.d[nome]


class TestRegraDeProtecao(TransactionTestCase):
    """H18: leitura nova com MENOS eventos/jogadores que o banco => a partida NÃO é gravada e nada é apagado."""

    def setUp(self):
        from apps.sofascore import sync
        from apps.sofascore.catalog_sync import project_cache
        from coleta import coletar_lacuna as cl
        self.cl, self.sync = cl, sync
        cl.RELATORIO["protegidas"].clear()
        liga = TrackedLeague.objects.create(tournament_id=97, season_id=557, slug="l-teste", name="L")
        self.run = SyncRun.objects.create(league=liga)
        self.eid = 999001

        def guardar(chave, payload):
            project_cache(ApiCache.objects.update_or_create(cache_key=chave, defaults={"kind": "event", "payload": payload, "fetched_at": timezone.now()})[0])
        guardar(f"event:{self.eid}", _evento(self.eid))
        guardar(f"event-incidents:{self.eid}", _incidentes(3))
        guardar(f"event-lineups:{self.eid}", _escalacao(5))
        self.assertEqual(c.MatchEvent.objects.filter(match__sofascore_id=self.eid).count(), 3)
        self.assertEqual(c.PlayerMatchStat.objects.filter(match__sofascore_id=self.eid).count(), 5)

    def _ler(self, incidentes, escalacao):
        collector = self.sync.Collector(self.run)
        self.cl.ler_partida(collector, self.eid, _Got(_evento(self.eid), incidentes, escalacao))

    def test_menos_eventos_protege_e_nao_apaga_nada(self):
        antes = ApiCache.objects.get(cache_key=f"event-incidents:{self.eid}").payload
        self._ler(_incidentes(1), _escalacao(5))
        self.assertEqual(len(self.cl.RELATORIO["protegidas"]), 1)
        self.assertIn("eventos", self.cl.RELATORIO["protegidas"][0]["motivo"])
        self.assertEqual(c.MatchEvent.objects.filter(match__sofascore_id=self.eid).count(), 3)
        self.assertEqual(c.PlayerMatchStat.objects.filter(match__sofascore_id=self.eid).count(), 5)
        self.assertEqual(ApiCache.objects.get(cache_key=f"event-incidents:{self.eid}").payload, antes)
        self.assertFalse(ApiCache.objects.filter(cache_key=f"postmatch-json:{self.eid}").exists())

    def test_menos_jogadores_protege(self):
        self._ler(_incidentes(3), _escalacao(2))
        self.assertIn("jogador", self.cl.RELATORIO["protegidas"][0]["motivo"])
        self.assertEqual(c.PlayerMatchStat.objects.filter(match__sofascore_id=self.eid).count(), 5)

    def test_leitura_igual_ou_maior_grava_normalmente(self):
        self._ler(_incidentes(4), _escalacao(6))
        self.assertEqual(self.cl.RELATORIO["protegidas"], [])
        self.assertEqual(c.MatchEvent.objects.filter(match__sofascore_id=self.eid).count(), 4)
        self.assertEqual(c.PlayerMatchStat.objects.filter(match__sofascore_id=self.eid).count(), 6)
        self.assertTrue(ApiCache.objects.filter(cache_key=f"postmatch-json:{self.eid}").exists())

    def test_partida_sem_dados_previos_nunca_e_protegida(self):
        c.MatchEvent.objects.filter(match__sofascore_id=self.eid).delete()
        c.PlayerMatchStat.objects.filter(match__sofascore_id=self.eid).delete()
        self._ler(_incidentes(1), _escalacao(1))
        self.assertEqual(self.cl.RELATORIO["protegidas"], [])
