"""Faixas da classificação e textos das vagas conforme o campeão continental configurado.
Rodar: python manage.py test apps.sofascore.tests_qualification_zones --settings=config.test_settings"""
import random
from types import SimpleNamespace

from django.test import TestCase

from apps.catalog import models as c
from . import qualification as q
from .season_forecast import PROFILES, qualification_columns, qualification_notes, regulation_zones

GREMIO, PALMEIRAS = "5926", "1963"
#: Ordem da tabela em 28/11/2026 no que importa: Palmeiras 2º e Grêmio 16º.
IDS = [PALMEIRAS if p == 2 else GREMIO if p == 16 else str(p) for p in range(1, 21)]
LIGA = SimpleNamespace(tournament_id=325, season_id=87678)


def config(**extra):
    return {**PROFILES[(325, 87678)]["qualification"], **extra}


def linhas():
    return [{"team_id": t, "team_name": "Palmeiras" if t == PALMEIRAS else f"T{t}", "position": p, "zone_color": "x", "zone_description": "fonte"}
            for p, t in enumerate(IDS, 1)]


class FaixasTests(TestCase):
    def posicoes(self, **extra):
        return q.area_positions(q.from_config(IDS, config(**extra)))

    def test_sem_campeao_brasileiro_repete_as_faixas_base(self):
        a = self.posicoes()
        self.assertEqual((a[q.GROUPS], a[q.PRE], a[q.SULA], a[q.REB]),
                         ([1, 2, 3, 4], [5, 6], [7, 8, 9, 10, 11, 12], [17, 18, 19, 20]))

    def test_palmeiras_campeao_desloca_as_faixas(self):
        a = self.posicoes(libertadores_winner=PALMEIRAS)
        self.assertEqual((a[q.GROUPS], a[q.PRE], a[q.SULA]), ([1, 2, 3, 4, 5], [6, 7], [8, 9, 10, 11, 12, 13]))

    def temporada(self, **extra):
        comp = c.Competition.objects.create(name="Série A", sofascore_id=325, format="liga")
        c.Season.objects.create(competition=comp, sofascore_id=87678, year_start=2026, year_end=2026, format_config={"qualification": config(**extra)} if extra else None)

    def test_tabela_sem_titulo_brasileiro_fica_como_a_fonte_mandou(self):
        self.temporada(continental_definido=True)
        rows = linhas()
        self.assertEqual(regulation_zones(rows, LIGA), rows)

    def test_tabela_com_palmeiras_campeao_e_repintada(self):
        self.temporada(libertadores_winner=PALMEIRAS, continental_definido=True)
        out = regulation_zones(linhas(), LIGA)
        textos = [r["zone_description"] for r in out]
        self.assertEqual(textos[:5], ["Copa Libertadores"] * 5)
        self.assertEqual(textos[5:7], ["Copa Libertadores Qualification"] * 2)
        self.assertEqual(textos[7:13], ["Copa Sudamericana"] * 6)
        self.assertEqual(textos[13:15], [None] * 2)
        self.assertEqual(textos[15], "Copa Libertadores")  # Grêmio, vice da Copa (nota de rodapé à parte)
        self.assertEqual(textos[16:], ["Rebaixamento"] * 4)
        self.assertEqual((out[0]["zone_color"], out[5]["zone_color"], out[7]["zone_color"], out[16]["zone_color"]),
                         ("#10b981", "#84cc16", "#3b82f6", "#ef4444"))

    def test_vice_da_copa_fica_com_a_vaga_direta_quando_o_campeao_ganhou_a_libertadores(self):
        self.temporada(libertadores_winner=PALMEIRAS, continental_definido=True)
        out = {r["team_id"]: r for r in regulation_zones(linhas(), LIGA)}
        self.assertEqual(out[GREMIO]["zone_description"], "Copa Libertadores"); self.assertIn("§5º", out[GREMIO]["zone_footnote"])
        self.assertEqual(out[GREMIO]["zone_color"], out["1"]["zone_color"])

    def test_outra_liga_nao_muda(self):
        rows = linhas()
        self.assertEqual(regulation_zones(rows, SimpleNamespace(tournament_id=390, season_id=89840)), rows)

    def test_faixas_provadas_batem_com_a_regra_em_tabelas_sorteadas(self):
        policy = q.from_config(IDS, config(libertadores_winner=PALMEIRAS))
        champion, gremio = IDS.index(PALMEIRAS), IDS.index(GREMIO)
        rng = random.Random(7)
        conferidas = 0
        while conferidas < 3000:
            order = rng.sample(range(20), 20)
            if order.index(champion) > 4 or order.index(gremio) < 7:
                continue
            conferidas += 1
            r = policy(order)
            self.assertEqual(r[q.GROUPS] - {gremio}, set(order[:5]))
            self.assertEqual(r[q.PRE], set(order[5:7]))
            self.assertEqual(r[q.SULA], set(order[7:13]))

    def test_quem_nao_sai_dos_cinco_primeiros_tem_grupos_comprovado(self):
        policy = q.from_config(IDS, config(libertadores_winner=PALMEIRAS))
        champion, gremio, time = IDS.index(PALMEIRAS), IDS.index(GREMIO), 3
        faixas = q.champion_proof_columns(policy)
        self.assertIn("aux-cg6", [f["id"] for f in faixas])

        def provas(posicoes):
            """Provas como `mathematical_certainties` as daria para um clube preso entre as posições dadas."""
            saida = {}
            for coluna in faixas:
                alvo = set(coluna["positions"])
                if posicoes <= alvo or not posicoes & alvo:
                    saida[coluna["id"]] = dict(value=int(posicoes <= alvo), best_position=min(posicoes), worst_position=max(posicoes))
            return saida
        tabela = [{} for _ in IDS]
        tabela[champion] = provas({2})
        tabela[gremio] = provas(set(range(12, 19)))
        for posicoes, esperado in (({4, 5}, (1, 0, 0)), ({6, 7}, (0, 1, 0)), ({9, 12}, (0, 0, 1)), ({5, 6}, (None, None, 0))):
            tabela[time] = provas(posicoes)
            if posicoes == {5, 6}:
                tabela[time]["aux-gar"] = dict(value=1, best_position=5, worst_position=6)
            saida = q.policy_certainties(linhas(), tabela, policy)[time]
            self.assertEqual(tuple((saida.get(k) or {}).get("value") for k in (q.GROUPS, q.PRE, q.SULA)), esperado, posicoes)
        tabela[gremio] = provas(set(range(5, 19)))          # finalista ainda alcança as faixas: nenhuma prova nova
        tabela[time] = provas({4, 5})
        self.assertNotIn(q.GROUPS, q.policy_certainties(linhas(), tabela, policy)[time])

    def test_devolucao_muda_as_faixas_so_nas_tabelas_em_que_o_gremio_cai(self):
        policy = q.from_config(IDS, config(libertadores_winner=PALMEIRAS, devolve_rebaixado=True))
        champion, gremio = IDS.index(PALMEIRAS), IDS.index(GREMIO)
        rng = random.Random(11)
        casos = {True: 0, False: 0}
        while min(casos.values()) < 800:
            order = rng.sample(range(20), 20)
            if order.index(champion) > 4 or order.index(gremio) < 7:
                continue
            caiu = order.index(gremio) >= 16
            casos[caiu] += 1
            r = policy(order)
            g, p = (6, 8) if caiu else (5, 7)
            self.assertEqual(r[q.GROUPS] - {gremio}, set(order[:g]))
            self.assertEqual(r[q.PRE], set(order[g:p]))
            self.assertEqual(r[q.SULA], set(order[p:p + 6]))
            self.assertEqual(gremio in r[q.GROUPS], not caiu)

    def test_no_z4_antes_do_fim_as_cores_nao_mudam(self):
        ids = [GREMIO if p == 18 else PALMEIRAS if p == 2 else str(p) for p in range(1, 21)]
        policy = q.from_config(ids, config(libertadores_winner=PALMEIRAS, devolve_rebaixado=True))
        self.assertEqual(q.area_positions(policy)[q.GROUPS], [1, 2, 3, 4, 5])
        self.assertEqual(q.area_positions(policy, encerrada=True)[q.GROUPS], [1, 2, 3, 4, 5, 6])
        self.assertEqual(q.area_positions(policy, encerrada=True)[q.SULA], [9, 10, 11, 12, 13, 14])

    def test_com_a_queda_em_aberto_so_se_comprova_o_que_vale_nos_dois_casos(self):
        policy = q.from_config(IDS, config(libertadores_winner=PALMEIRAS, devolve_rebaixado=True))
        champion, gremio, time = IDS.index(PALMEIRAS), IDS.index(GREMIO), 3
        faixas = q.champion_proof_columns(policy)

        def provas(posicoes):
            return {col["id"]: dict(value=int(posicoes <= set(col["positions"])), best_position=min(posicoes), worst_position=max(posicoes))
                    for col in faixas if posicoes <= set(col["positions"]) or not posicoes & set(col["positions"])}
        tabela = [{} for _ in IDS]
        tabela[champion] = provas({2})
        tabela[gremio] = provas(set(range(12, 19)))          # pode cair ou não
        casos = (({4, 5}, (1, 0, 0)), ({6}, (None, None, None)), ({7}, (0, 1, 0)), ({8}, (0, None, None)), ({9, 13}, (0, 0, 1)), ({14}, (0, 0, None)))
        for posicoes, esperado in casos:
            tabela[time] = provas(posicoes)
            saida = q.policy_certainties(linhas(), tabela, policy)[time]
            self.assertEqual(tuple((saida.get(k) or {}).get("value") for k in (q.GROUPS, q.PRE, q.SULA)), esperado, posicoes)

    def test_sem_campeao_finalista_nao_ha_faixas_novas(self):
        for extra in ({}, {"libertadores_winner": "1"}):
            self.assertEqual(q.champion_proof_columns(q.from_config(IDS, config(**extra))), [])

    def test_textos_nos_tres_momentos(self):
        colunas = qualification_columns(20)
        antes = qualification_notes(config(), linhas(), colunas)
        self.assertIn("supõem o cenário-base", antes[1])
        sem = qualification_notes(config(continental_definido=True), linhas(), colunas)
        self.assertIn("sem campeão brasileiro", sem[1])
        a = self.posicoes(libertadores_winner=PALMEIRAS)
        colunas = [{**col, "positions": a.get(col["id"], col["positions"])} for col in colunas]
        com = qualification_notes(config(libertadores_winner=PALMEIRAS), linhas(), colunas)
        self.assertIn("Palmeiras campeão da Libertadores 2026", com[0])
        self.assertIn("fase de grupos do 1º ao 5º", com[0])
        self.assertIn("Sul-Americana do 8º ao 13º", com[0])
