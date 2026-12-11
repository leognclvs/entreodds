"""Transmissão ao vivo: fila do coletor, desligamento por bloqueio/limite, foto da partida e permissões.
Rodar: python manage.py test apps.sofascore.tests_broadcast --settings=config.test_settings"""
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from . import broadcast
from .models import ApiCache, TrackedLeague
from .public_pages import NotProvided, PageBlocked
from .transform import live_matches


def evento(eid, status="inprogress", home=1, away=0):
    return {"id": eid, "status": {"type": status, "code": 7, "description": "2nd half"}, "tournament": {"name": "Série A", "uniqueTournament": {"id": 325, "name": "Brasileirão"}},
            "season": {"id": 87678}, "homeTeam": {"id": 10, "name": "Mandante", "nameCode": "MAN"}, "awayTeam": {"id": 20, "name": "Visitante", "nameCode": "VIS"},
            "homeScore": {"current": home}, "awayScore": {"current": away}, "startTimestamp": 1795737000}


class Relogio:
    def __init__(self):
        self.now = timezone.now()

    def __call__(self):
        return self.now

    def avancar(self, segundos):
        self.now += timedelta(seconds=segundos)


class ColetorTests(TestCase):
    def setUp(self):
        TrackedLeague.objects.create(tournament_id=325, season_id=87678, name="Série A", slug="serie-a", is_active=True)
        self.relogio, self.projetados = Relogio(), []
        self.coletor = broadcast.Collector(project=lambda key, priority: self.projetados.append(key), clock=self.relogio)
        self.pedidos = []
        self.ao_vivo = [evento(1), evento(2)]

        def lista():
            self.pedidos.append(("live", None))
            return self.ao_vivo

        def ler(eid, nome):
            self.pedidos.append((nome, eid))
            return evento(eid) if nome == "event" else [{"period": "ALL", "groups": []}]
        sem_trava = patch("apps.sofascore.broadcast.COLLECTION_LOCK", Path("trava-inexistente"))
        sem_trava.start()
        self.addCleanup(sem_trava.stop)
        for alvo, falso in (("apps.sofascore.client.load_live_events", lista), ("apps.sofascore.broadcast._load", ler)):
            patcher = patch(alvo, side_effect=falso)
            patcher.start()
            self.addCleanup(patcher.stop)

    def controle(self, **extra):
        return {**dict(running=True, session="a", scope="all", cadence=30, max_requests=1000,
                       expires_at=(self.relogio.now + timedelta(hours=1)).isoformat()), **extra}

    def passos(self, controle, no_ar, n):
        for _ in range(n):
            self.coletor.step(controle, no_ar)

    def test_jogo_no_ar_vem_antes_dos_demais(self):
        controle = self.controle()
        self.passos(controle, 2, 8)
        self.assertEqual(self.pedidos[0], ("live", None))
        self.assertEqual({eid for _, eid in self.pedidos[1:8]}, {2})                       # 7 recursos do jogo no ar primeiro
        self.passos(controle, 2, 1)
        self.assertEqual(self.pedidos[-1][1], 1)
        self.assertIn(self.pedidos[-1][0], broadcast.CORE)                                  # depois, o essencial dos outros

    def test_abrangencia_so_no_ar_ignora_os_demais(self):
        self.passos(self.controle(scope="on_air"), 2, 20)
        self.assertEqual({eid for nome, eid in self.pedidos if nome != "live"}, {2})

    def test_estatisticas_voltam_no_ritmo_escolhido(self):
        controle = self.controle(scope="on_air")
        self.passos(controle, 1, 8)
        self.pedidos.clear()
        self.relogio.avancar(29)
        self.passos(controle, 1, 5)
        self.assertNotIn(("statistics", 1), self.pedidos)
        self.relogio.avancar(2)
        self.passos(controle, 1, 5)
        self.assertIn(("statistics", 1), self.pedidos)
        self.assertIn("event-stats:1", self.projetados)
        self.assertNotIn(("lineups", 1), self.pedidos)                                      # escalação: o dobro do intervalo

    def test_jogo_que_sai_da_lista_recebe_uma_leitura_final(self):
        controle = self.controle(scope="on_air")
        self.passos(controle, 1, 8)
        self.ao_vivo = [evento(2)]
        self.relogio.avancar(31)
        self.pedidos.clear()
        self.passos(controle, 1, 20)
        finais = [nome for nome, eid in self.pedidos if eid == 1]
        self.assertEqual(sorted(finais), sorted(["event", *broadcast.RESOURCES]))
        self.assertNotIn(1, self.coletor.finishing)

    def test_jogo_que_acabou_com_a_coleta_desligada_e_confirmado_ao_religar(self):
        ApiCache.objects.create(cache_key="live", kind="live", payload=[evento(9)], fetched_at=self.relogio.now - timedelta(hours=2))
        controle = self.controle(scope="on_air")
        self.passos(controle, 1, 20)
        self.assertEqual([nome for nome, eid in self.pedidos if eid == 9], ["event"])        # fora do ar: só o cabeçalho
        self.assertEqual(ApiCache.objects.get(cache_key="live:pending-finish").payload["ids"], [])

    def test_bloqueio_desliga_a_coleta(self):
        broadcast.write_state(broadcast.CONTROL, self.controle())
        with patch("apps.sofascore.client.load_live_events", side_effect=PageBlocked("HTTP 403")):
            estado, pediu = broadcast.run_once(self.coletor, broadcast.read_state(broadcast.CONTROL))
        self.assertEqual((estado, pediu), ("blocked", True))
        self.assertFalse(broadcast.read_state(broadcast.CONTROL)["running"])

    def test_limites_de_pedidos_e_de_tempo(self):
        controle = self.controle(max_requests=2)
        self.assertEqual(broadcast.run_once(self.coletor, controle)[0], "running")
        self.assertEqual(broadcast.run_once(self.coletor, controle)[0], "running")
        self.assertEqual(broadcast.run_once(self.coletor, controle), ("limit", False))
        vencido = self.controle(session="b", expires_at=(self.relogio.now - timedelta(seconds=1)).isoformat())
        self.assertEqual(broadcast.run_once(self.coletor, vencido), ("limit", False))
        self.assertEqual(len(self.pedidos), 2)

    def test_desligado_nao_pede_nada(self):
        self.assertEqual(broadcast.run_once(self.coletor, {"running": False}), ("idle", False))
        self.assertEqual(self.pedidos, [])

    def test_recurso_ausente_espera_mais(self):
        with patch("apps.sofascore.broadcast._load", side_effect=NotProvided("404")):
            self.coletor.step(self.controle(scope="on_air"), 1)
            self.coletor.step(self.controle(scope="on_air"), 1)
        (task, quando), = self.coletor.due.items()
        self.assertGreaterEqual((quando - self.relogio.now).total_seconds(), broadcast.MISSING_RETRY)


class PlacarParadoTests(TestCase):
    def test_confirmacao_antiga_marca_o_placar_como_parado(self):
        agora = timezone.now()
        for atras, parado in ((20, False), (600, True)):
            (linha,) = live_matches([{**evento(1), "_live_confirmed_at": (agora - timedelta(seconds=atras)).isoformat()}])
            self.assertIs(linha["live_stale"], parado, atras)
            self.assertTrue(linha["live_confirmed_at"])


class FotoEPermissoesTests(TestCase):
    def setUp(self):
        agora = timezone.now()
        ApiCache.objects.create(cache_key="event:1", kind="event", payload=evento(1, home=2, away=1), fetched_at=agora)
        ApiCache.objects.create(cache_key="event-stats:1", kind="event", fetched_at=agora, payload=[{"period": "ALL", "groups": [
            {"groupName": "Match overview", "statisticsItems": [{"key": "ballPossession", "name": "Ball possession", "home": "58%", "away": "42%", "homeValue": 58, "awayValue": 42}]},
            {"groupName": "Shots", "statisticsItems": [{"key": "ballPossession", "home": "58%", "away": "42%"}]}]}])
        ApiCache.objects.create(cache_key="event-incidents:1", kind="event", fetched_at=agora, payload=[
            {"incidentType": "goal", "isHome": True, "time": 10, "player": {"shortName": "A. Um"}, "assist1": {"name": "Dois"}},
            {"incidentType": "substitution", "isHome": False, "time": 60, "playerIn": {"name": "Entra"}, "playerOut": {"name": "Sai"}},
            {"incidentType": "period", "text": "HT", "time": 45}])

    def test_foto_da_partida(self):
        foto = broadcast.match_snapshot(1)
        self.assertEqual((foto["status"], foto["score"]["home"], foto["score"]["away"], foto["home"]["short"]), ("live", 2, 1, "MAN"))
        self.assertEqual([s["label"] for s in foto["periods"][0]["stats"]], ["Posse de bola"])
        self.assertEqual([(i["type"], i["player"], i["other"]) for i in foto["incidents"]],
                         [("substitution", "Entra", "Sai"), ("goal", "A. Um", "Dois")])
        self.assertIsNone(broadcast.match_snapshot(999))

    def test_saida_publica_mostra_a_partida_no_ar(self):
        broadcast.set_output({"event_id": 1, "view": "estatisticas"})
        resposta = APIClient().get("/api/sofascore/broadcast/output/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual((resposta.data["output"]["view"], resposta.data["match"]["event_id"]), ("estatisticas", 1))

    @override_settings(PUBLIC_CACHE_SECONDS=30)
    def test_saida_nunca_fica_no_cache_publico(self):
        cliente = APIClient()
        broadcast.set_output({"event_id": 1, "view": "placar"})
        cliente.get("/api/sofascore/broadcast/output/")
        broadcast.set_output({"view": "lances"})
        self.assertEqual(cliente.get("/api/sofascore/broadcast/output/").json()["output"]["view"], "lances")

    def test_saida_recusa_valores_invalidos(self):
        for mudanca in ({"view": "x"}, {"period": "3RD"}, {"event_id": "abc"}, {"stats": "posse"}):
            with self.assertRaises(ValueError):
                broadcast.set_output(mudanca)

    @override_settings(DEBUG=False)
    def test_painel_so_para_a_equipe(self):
        cliente = APIClient()
        self.assertIn(cliente.get("/api/sofascore/broadcast/panel/").status_code, (401, 403))
        self.assertIn(cliente.post("/api/sofascore/broadcast/panel/", {"action": "start"}, format="json").status_code, (401, 403))
        Usuario = get_user_model()
        comum = Usuario.objects.create_user(**{Usuario.USERNAME_FIELD: "comum@teste.local"}, password="x")
        cliente.force_authenticate(comum)
        self.assertEqual(cliente.post("/api/sofascore/broadcast/panel/", {"action": "start"}, format="json").status_code, 403)
        comum.is_staff = True
        comum.save()
        resposta = cliente.post("/api/sofascore/broadcast/panel/", {"action": "start", "scope": "all", "cadence": 30}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta.data["control"]["running"])
        self.assertEqual(cliente.post("/api/sofascore/broadcast/panel/", {"action": "start", "cadence": 1}, format="json").status_code, 400)
        self.assertFalse(cliente.post("/api/sofascore/broadcast/panel/", {"action": "stop"}, format="json").data["control"]["running"])
