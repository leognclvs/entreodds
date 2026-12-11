from django.test import TestCase

from . import transform


def table(name, teams, text=None, tid=1281):
    rows = [{"team": {"id": i + 1, "name": n}, "position": i + 1, "points": 10 - i, "promotion": {"text": text} if text and i < 2 else None} for i, n in enumerate(teams)]
    return {"name": name, "rows": rows, "tournament": {"uniqueTournament": {"id": tid}}}


class StandingsPhasesTests(TestCase):
    def test_promotion_preliminary_playoffs_have_a_translated_promotion_zone(self):
        for tournament in (18, 53):
            row = transform.standings([table('League', ['A'], 'Qualification Playoffs', tid=tournament)])[0]
            self.assertEqual(row['zone_description'], 'Playoff de acesso (fase preliminar)')
            self.assertEqual(row['zone_color'], '#84cc16')

    def test_italian_playout_does_not_claim_an_opponent_from_another_division(self):
        row = transform.standings([table('Serie B', ['A'], 'Relegation Playoffs', tid=53)])[0]
        self.assertEqual(row['zone_description'], 'Playoff de permanência (entre clubes da Série B)')
        self.assertEqual(row['zone_color'], '#f59e0b')

    def test_tabela_unica_seguida_de_grupos_vira_primeira_e_segunda_fase(self):
        rows = transform.standings([
            table("Brasileiro Serie C 2026", ["A", "B", "C"], "Main round"),
            table("Brasileiro Serie C 2026, Main Round, Group B", ["D", "E"], "Playoffs"),
            table("Brasileiro Serie C 2026, Main Round, Group C", ["F", "G"], "Playoffs"),
        ])
        phases = [(r["phase"], r["group"]) for r in rows]
        self.assertEqual(phases[0], ("Primeira fase", "Primeira fase"))
        self.assertIn(("Segunda fase", "Grupo B"), phases)
        self.assertEqual({r["zone_description"] for r in rows if r["phase"] == "Segunda fase" and r["zone_description"]}, {"Acesso à Série B (os líderes dos grupos disputam o título)"})
        self.assertIn("Classificado à 2ª fase", {r["zone_description"] for r in rows})

    def test_grupos_em_ordem_natural(self):
        names = [f"Brasileiro Serie D 2026, Group A{n}" for n in (1, 10, 11, 2, 3)]
        rows = transform.standings([table(n, ["X", "Y"], tid=10326) for n in names])
        ordem = list(dict.fromkeys(r["group"] for r in rows))
        self.assertEqual(ordem, ["Grupo A1", "Grupo A2", "Grupo A3", "Grupo A10", "Grupo A11"])
        self.assertEqual({r["phase"] for r in rows}, {"Primeira fase"})

    def test_pontos_corridos_nao_tem_fase(self):
        rows = transform.standings([table("Liga", ["A", "B"])])
        self.assertIsNone(rows[0]["phase"])


class FixturesPhasesTests(TestCase):
    @staticmethod
    def event(i, rnd, tournament, slug=None, ts=0):
        info = {"round": rnd, **({"slug": slug, "name": "Final"} if slug else {})}
        return {"id": i, "roundInfo": info, "tournament": {"name": tournament}, "startTimestamp": ts or i,
                "homeTeam": {"id": 1, "name": "A"}, "awayTeam": {"id": 2, "name": "B"}}

    def test_grupos_reaproveitando_numero_de_rodada_viram_segunda_fase(self):
        items = transform.fixtures([
            self.event(1, 1, "Serie C 2026", ts=100), self.event(2, 1, "Serie C 2026, Main Round, Group B", ts=900),
            self.event(3, 2, "Serie C 2026", ts=200), self.event(4, 9, "Serie C 2026", slug="final", ts=999),
        ])
        by_id = {i["id"]: i for i in items}
        self.assertEqual(by_id["1"]["round_label"], "Primeira fase · Rodada 1")
        self.assertEqual(by_id["2"]["round_label"], "Segunda fase · Rodada 1")
        self.assertNotEqual(by_id["1"]["matchday"], by_id["2"]["matchday"])
        self.assertEqual(by_id["4"]["round_label"], "Final")
        self.assertLess(by_id["3"]["matchday"], by_id["2"]["matchday"])

    def test_playoffs_de_acesso_nao_se_misturam_com_a_final(self):
        items = transform.fixtures([
            self.event(1, 29, "Serie D, Knockout Stage", slug="final", ts=300),
            self.event(2, 29, "Serie D, Promotion playoffs", slug="final", ts=100),
        ])
        labels = {i["id"]: i["round_label"] for i in items}
        self.assertEqual(labels, {"1": "Final", "2": "Playoffs de acesso · Final"})
        self.assertEqual({i["id"]: i.get("tie_rule") for i in items}, {"1": None, "2": "pontos_campanha"})
        rel = transform.fixtures([self.event(3, 29, "Serie C, Relegation play-offs", slug="final", ts=50), self.event(4, 29, "Serie C, Knockout Stage", slug="final", ts=60)])
        self.assertEqual({i["id"]: i["round_label"] for i in rel}, {"3": "Playoffs de rebaixamento · Final", "4": "Final"})


class LegsTests(TestCase):
    def test_ida_e_volta_agrupados_por_confronto(self):
        def ev(i, home, away, ts):
            return {"id": i, "roundInfo": {"round": 29, "slug": "final", "name": "Final"}, "tournament": {"name": "Serie D, Promotion playoffs"},
                    "startTimestamp": ts, "homeTeam": {"id": home, "name": str(home)}, "awayTeam": {"id": away, "name": str(away)}}
        items = transform.fixtures([ev(1, 1, 2, 100), ev(2, 3, 4, 110), ev(3, 2, 1, 200), ev(4, 4, 3, 210)])
        by_id = {i["id"]: i for i in items}
        self.assertEqual([by_id[k]["leg"] for k in "1234"], ["Ida", "Ida", "Volta", "Volta"])
        self.assertEqual(by_id["1"]["tie_start"], by_id["3"]["tie_start"])
        self.assertNotEqual(by_id["1"]["tie_start"], by_id["2"]["tie_start"])


class BracketTreesTests(TestCase):
    def test_varias_arvores_com_titulos(self):
        def tree(name):
            return {"name": name, "rounds": [{"id": 1, "order": 1, "description": "Final", "blocks": [{"order": 1, "participants": []}]}]}
        out = transform.bracket([tree("Brasileiro Serie D 2026, Knockout stage"), tree("Playoffs")])
        self.assertEqual([t["title"] for t in out["trees"]], ["Mata-mata", "Playoffs de acesso"])
        self.assertEqual([t["kind"] for t in out["trees"]], ["chave", "playoffs"])
        unica = transform.bracket([tree("Brasileiro Serie C 2026, Playoffs")])
        self.assertEqual((unica["trees"][0]["title"], unica["trees"][0]["kind"]), ("Final", "chave"))
        rebaixamento = transform.bracket([tree("Brasileiro Serie C 2026, Relegation play-offs")])
        self.assertEqual((rebaixamento["trees"][0]["title"], rebaixamento["trees"][0]["kind"]), ("Playoffs de rebaixamento", "playoffs"))
        self.assertEqual(out["rounds"], out["trees"][0]["rounds"])


class PenaltyScoreTests(TestCase):
    def test_placar_de_jogo_decidido_nos_penaltis_nao_usa_o_placar_dos_penaltis(self):
        self.assertEqual(transform.regular_goals({"current": 6, "display": 0, "penalties": 6, "normaltime": 0}), 0)
        self.assertEqual(transform.regular_goals({"current": 5, "display": 1, "penalties": 4, "normaltime": 1}), 1)
        self.assertEqual(transform.regular_goals({"current": 5, "penalties": 4}), 1)
        self.assertEqual(transform.regular_goals({"current": 3, "penalties": 4, "normaltime": 1, "extra1": 1, "extra2": 1}), 3)
        self.assertEqual(transform.regular_goals({"current": 2}), 2)
        self.assertIsNone(transform.regular_goals(None))


class CompeticoesContinentaisTests(TestCase):
    def test_zonas_da_fase_de_liga_da_uefa(self):
        rows = transform.standings([table("UEFA Champions League 26/27", ["A", "B"], "Playoffs", tid=7)])
        self.assertEqual(rows[0]["zone_description"], "Oitavas de final (classificação direta)")
        rows = transform.standings([table("UEFA Champions League 26/27", ["A", "B"], "Qualification Playoffs", tid=7)])
        self.assertEqual(rows[0]["zone_description"], "Playoff do mata-mata (disputa vaga nas oitavas)")

    def test_libertadores_grupos_chamam_fase_de_grupos(self):
        rows = transform.standings([table(f"CONMEBOL Libertadores 2026, Group {g}", ["A", "B"], "Playoffs", tid=384) for g in "AB"])
        self.assertEqual({r["phase"] for r in rows}, {"Fase de grupos"})
        self.assertEqual(rows[0]["zone_description"], "Oitavas de final")

    def test_nomes_das_chaves_de_qualificacao(self):
        self.assertEqual(transform._tree_title("UEFA Champions League 26/27, Qualification"), "Qualificação")
        self.assertEqual(transform._tree_title("UEFA Champions League 26/27, Playoff Round"), "Playoff de qualificação")
        self.assertEqual(transform.stage_label("1/8"), "Oitavas de final")
        self.assertEqual(transform.stage_label("Playoff round"), "Playoff de qualificação")

    def test_rodadas_nomeadas_com_codigo_alto_sao_coletadas(self):
        from .sync import round_specs
        specs = round_specs([{"name": "Playoff round", "slug": "playoff-round", "round": 636, "prefix": "Qualification"}, {"round": 5}])
        self.assertIn((636, "playoff-round", "Qualification"), specs)


class AtualizacaoDiariaTests(TestCase):
    def test_proximo_horario_fixo_no_fuso_do_site(self):
        from datetime import datetime, time
        from django.utils import timezone
        from .sync import next_daily_run
        antes = timezone.make_aware(datetime(2026, 11, 4, 2, 0))
        depois = timezone.make_aware(datetime(2026, 11, 4, 9, 0))
        self.assertEqual(timezone.localtime(next_daily_run(time(3, 30), antes)).strftime("%d/%m %H:%M"), "04/11 03:30")
        self.assertEqual(timezone.localtime(next_daily_run(time(3, 30), depois)).strftime("%d/%m %H:%M"), "05/11 03:30")

    def test_liga_com_horario_fixo_so_e_coletada_na_hora(self):
        from datetime import time, timedelta
        from django.utils import timezone
        from .models import SyncRun, TrackedLeague
        from .sync import schedule_due
        liga = TrackedLeague.objects.create(tournament_id=999, season_id=1, slug="teste-diario", is_active=True, sync_enabled=True, sync_daily_time=time(4, 0))
        schedule_due()
        liga.refresh_from_db()
        self.assertIsNotNone(liga.next_sync_at)
        self.assertFalse(SyncRun.objects.filter(league=liga).exists())
        liga.next_sync_at = timezone.now() - timedelta(minutes=1)
        liga.save()
        schedule_due()
        self.assertTrue(SyncRun.objects.filter(league=liga).exists())


class ConfigurarAtualizacaoDiariaTests(TestCase):
    def liga(self, tid, season, slug):
        from .models import TrackedLeague
        return TrackedLeague.objects.create(tournament_id=tid, season_id=season, slug=slug, sync_enabled=True)

    def test_liga_a_temporada_recente_ganha_horario_e_antiga_desliga(self):
        from django.core.management import call_command
        from .models import TrackedLeague
        nova = self.liga(1, 20, "a-2026")
        antiga = self.liga(1, 10, "a-2025")
        outra = self.liga(2, 5, "b-2026")
        call_command("configure_daily_sync", stdout=__import__("io").StringIO())
        for item in (nova, antiga, outra):
            item.refresh_from_db()
        self.assertTrue(nova.sync_enabled and nova.sync_daily_time)
        self.assertFalse(antiga.sync_enabled)
        self.assertNotEqual(nova.sync_daily_time, outra.sync_daily_time)
        horario = nova.sync_daily_time
        call_command("configure_daily_sync", stdout=__import__("io").StringIO())
        nova.refresh_from_db()
        self.assertEqual(nova.sync_daily_time, horario)
