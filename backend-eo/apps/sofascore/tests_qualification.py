"""Testes das vagas à Libertadores/Sul-Americana 2027 da Série A 2026 (Art. 6º a 8º do REC da CBF).
Rodar: python manage.py test apps.sofascore.tests_qualification --settings=config.test_settings"""
import itertools
import random

from django.test import SimpleTestCase

from apps.predictions.season_forecast import mathematical_certainties, simulate
from . import qualification as q
from .season_forecast import PROFILES, qualification_columns

IDS = [str(i) for i in range(20)]          # índice = id; ordem de tabela é dada por cada teste
GREMIO, PALMEIRAS, ATLETICO = 15, 1, 6     # índices usados nos cenários


def politica(**kw):
    kw.setdefault("finalista_desloca_sula", True)       # regra completa (referência); o padrão atual do perfil é False
    kw.setdefault("devolve_rebaixado", True)           # a regra COM devolução continua suportada (liga-se quando o rebaixamento do finalista se confirmar)
    return q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], relegated=4, **kw)


def ordem_com(gremio_pos, palmeiras_pos=2):
    """Tabela final em que o Grêmio fica em `gremio_pos` (1–20) e o Palmeiras em `palmeiras_pos`; os demais em ordem."""
    outros = [i for i in range(20) if i not in (GREMIO, PALMEIRAS)]
    if gremio_pos == palmeiras_pos:
        palmeiras_pos = 1 if gremio_pos != 1 else 2
    ordem = [None] * 20
    ordem[gremio_pos - 1] = GREMIO
    ordem[palmeiras_pos - 1] = PALMEIRAS
    it = iter(outros)
    return [x if x is not None else next(it) for x in ordem]


class RegraDeVagasTests(SimpleTestCase):
    def test_cenario_base_gremio_fica_na_serie_a(self):
        for pos in range(1, 17):
            r = politica()(ordem_com(pos))
            self.assertIn(GREMIO, r[q.GROUPS], pos)
            self.assertNotIn(GREMIO, r[q.PRE] | r[q.SULA], pos)
            self.assertEqual(len(r[q.GROUPS]) + len(r[q.PRE]), 7, pos)
            self.assertEqual(len(r[q.SULA]), 6, pos)
            self.assertFalse(r[q.GROUPS] & r[q.PRE] or (r[q.GROUPS] | r[q.PRE]) & r[q.SULA], pos)

    def test_gremio_rebaixado_perde_a_vaga_e_ela_volta_para_a_tabela(self):
        for pos in range(17, 21):
            r = politica()(ordem_com(pos))
            self.assertNotIn(GREMIO, r[q.GROUPS] | r[q.PRE] | r[q.SULA], pos)
            self.assertEqual(len(r[q.GROUPS]) + len(r[q.PRE]), 7, pos)
            self.assertEqual(len(r[q.SULA]), 6, pos)

    def test_nunca_ha_libertadores_por_ocupar_a_posicao_do_gremio(self):
        # O erro antigo: quem terminava onde o Grêmio está hoje (15º) herdava a "vaga". Agora, ninguém além das vagas reais.
        ordem = ordem_com(15)
        r = politica()(ordem)
        outros = [c for c in range(20) if c != GREMIO]
        recebem = r[q.GROUPS] | r[q.PRE]
        self.assertEqual(sorted(c for c in recebem if c != GREMIO), sorted(ordem[:6]))   # só os 6 primeiros (Palmeiras incluído)
        self.assertNotIn(ordem[14] if ordem[14] != GREMIO else ordem[13], recebem)

    def test_resultado_da_final_da_copa_nao_altera_a_tabela(self):
        for pos in (3, 10, 15, 16, 17, 20):
            a = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], relegated=4)(ordem_com(pos))
            b = q.QualificationPolicy(IDS, [str(PALMEIRAS), str(GREMIO)], relegated=4)(ordem_com(pos))
            self.assertEqual(a, b, pos)

    def test_palmeiras_campeao_da_libertadores_libera_vagas(self):
        ordem = ordem_com(15, palmeiras_pos=2)
        base = politica()(ordem)
        lib = politica(libertadores_winner=str(PALMEIRAS))(ordem)
        self.assertIn(PALMEIRAS, lib[q.GROUPS])
        self.assertEqual(len(lib[q.GROUPS]) + len(lib[q.PRE]), 8)               # 7 nacionais + o campeão continental
        self.assertTrue((base[q.GROUPS] | base[q.PRE]) < (lib[q.GROUPS] | lib[q.PRE]))
        self.assertEqual(len(lib[q.SULA]), 6)
        self.assertNotIn(GREMIO, lib[q.PRE] | lib[q.SULA])

    def test_atletico_campeao_da_sul_americana_entra_direto_sem_tirar_vaga_de_quem_tem(self):
        ordem = ordem_com(15)
        r = politica(sudamericana_winner=str(ATLETICO))(ordem)
        self.assertIn(ATLETICO, r[q.GROUPS])
        self.assertNotIn(ATLETICO, r[q.SULA])
        self.assertEqual(len(r[q.GROUPS]) + len(r[q.PRE]), 8)
        # com o Atlético já entre os 4 primeiros, ele ocupa a CONMEBOL e a vaga da liga passa adiante (sempre 7 nacionais)
        ordem2 = list(ordem)
        ordem2.remove(ATLETICO)
        ordem2.insert(0, ATLETICO)
        r2 = politica(sudamericana_winner=str(ATLETICO))(ordem2)
        self.assertEqual(len(r2[q.GROUPS]) + len(r2[q.PRE]), 8)

    def test_dois_titulos_continentais_e_gremio_rebaixado_somas_coerentes(self):
        for pos, pal, atl in itertools.product((1, 10, 15, 17, 20), (None, str(PALMEIRAS)), (None, str(ATLETICO))):
            r = politica(libertadores_winner=pal, sudamericana_winner=atl)(ordem_com(pos))
            continentais = (pal is not None) + (atl is not None)
            self.assertEqual(len(r[q.GROUPS]) + len(r[q.PRE]), 7 + continentais, (pos, pal, atl))
            self.assertEqual(len(r[q.SULA]), 6)
            self.assertFalse(r[q.GROUPS] & r[q.PRE])
            self.assertFalse((r[q.GROUPS] | r[q.PRE]) & r[q.SULA])

    def test_inelegiveis_rebaixados_nunca_recebem_vaga(self):
        rng = random.Random(7)
        for _ in range(300):
            ordem = list(range(20))
            rng.shuffle(ordem)
            pal, atl = rng.choice([None, str(PALMEIRAS)]), rng.choice([None, str(ATLETICO)])
            r = politica(libertadores_winner=pal, sudamericana_winner=atl)(ordem)
            continentais = {int(x) for x in (pal, atl) if x}      # campeão continental entra pela vaga da CONMEBOL (ver H25, ambiguidades)
            for c in ordem[16:]:
                if c not in continentais:
                    self.assertNotIn(c, r[q.GROUPS] | r[q.PRE] | r[q.SULA])

    def test_configuracao_inconsistente_e_recusada(self):
        with self.assertRaises(ValueError):
            q.QualificationPolicy(IDS, ["999", str(PALMEIRAS)])
        with self.assertRaises(ValueError):
            q.QualificationPolicy(IDS, [str(PALMEIRAS)])

    def test_perfil_da_serie_a_2026_declara_a_regra(self):
        cfg = PROFILES[(325, 87678)]["qualification"]
        self.assertEqual(cfg["policy"], q.POLICY_NAME)
        self.assertEqual(sorted(cfg["copa_finalists"]), ["1963", "5926"])     # Palmeiras e Grêmio (ids Sofascore)

    def test_colunas_nao_atribuem_posicao_15(self):
        colunas = {c["id"]: c for c in qualification_columns(20)}
        self.assertNotIn(15, colunas["zone-0"]["positions"])
        self.assertEqual(colunas["zone-3"]["positions"], [17, 18, 19, 20])


def _linha(points=0):
    return dict(points=points, wins=points // 3, goals_for=points, goals_against=points // 2, goal_diff=points - points // 2, played=36)


class SimulacaoComVagasTests(SimpleTestCase):
    def setUp(self):
        pontos = [60, 74, 66, 63, 57, 54, 51, 50, 50, 47, 45, 45, 44, 43, 41, 41, 40, 38, 32, 21]   # índice 15 = Grêmio, 1 = Palmeiras
        self.rows = [_linha(p) for p in pontos]
        self.restantes = [(h, a) for h in range(20) for a in range(20) if h != a][:40]
        self.colunas = qualification_columns(20)

    def _simular(self, **kw):
        return simulate(self.rows, [], self.restantes, self.colunas, ['points', 'wins', 'goal_diff'], simulations=300, seed=3, resolver=politica(**kw))[0]

    def test_somas_das_colunas_e_regras_do_gremio(self):
        v = self._simular()
        soma = lambda col: sum(t.get(col, 0) for t in v)
        self.assertAlmostEqual(soma(q.GROUPS) + soma(q.PRE), 7)
        self.assertAlmostEqual(soma(q.SULA), 6)
        self.assertAlmostEqual(soma('zone-3'), 4)
        self.assertAlmostEqual(soma('champion'), 1)
        g = v[GREMIO]
        self.assertAlmostEqual(g.get(q.GROUPS, 0), 1 - g.get('zone-3', 0))        # Libertadores = 1 − rebaixamento
        self.assertEqual(g.get(q.SULA, 0), 0)
        self.assertEqual(g.get(q.PRE, 0), 0)

    def test_todo_time_tem_todas_as_chaves_de_vagas_sem_traco_na_tela(self):
        v = self._simular()
        for i, t in enumerate(v):
            for coluna in (q.GROUPS, q.PRE, q.SULA, 'zone-3', 'champion'):
                self.assertIn(coluna, t, (i, coluna))      # chave ausente aparece como "—" na tela

    def test_profundidade_das_vagas_por_cenario(self):
        self.assertEqual((politica().depth_libertadores, politica().depth_sula), (7, 13))
        self.assertEqual(politica(libertadores_winner=str(PALMEIRAS), sudamericana_winner=str(ATLETICO)).depth_libertadores, 9)

    def test_times_de_baixo_sem_chance_de_libertadores(self):
        v = self._simular()
        for i in (10, 11, 12, 13, 16, 17, 18, 19):                                # 9º/10º colocados para baixo, exceto o Grêmio
            self.assertEqual(v[i].get(q.GROUPS, 0) + v[i].get(q.PRE, 0), 0, i)

    def test_sem_resolver_o_comportamento_antigo_nao_muda(self):
        a = simulate(self.rows, [], self.restantes, [dict(id='x', positions=[1, 2, 3, 4, 15])], ['points', 'wins', 'goal_diff'], simulations=100, seed=1)[0]
        b = simulate(self.rows, [], self.restantes, [dict(id='x', positions=[1, 2, 3, 4, 15])], ['points', 'wins', 'goal_diff'], simulations=100, seed=1, resolver=None)[0]
        self.assertEqual(a, b)


class ComprovacoesTests(SimpleTestCase):
    def test_comprovacoes_derivadas_dos_limites_de_posicao(self):
        pontos = [80, 74, 66, 63, 57, 54, 51, 50, 50, 47, 45, 45, 44, 43, 41, 41, 40, 38, 32, 21]
        rows = [_linha(p) for p in pontos]
        rows[GREMIO] = _linha(41)
        restantes = [(0, 1), (2, 3)]                                               # 2 jogos: os limites de pontos decidem tudo que é provável
        pol = politica()
        aux = [dict(id='aux-top4', positions=[1, 2, 3, 4]), dict(id='aux-gar', positions=list(range(1, pol.guaranteed_depth + 1))), dict(id='aux-s12', positions=list(range(1, pol.depth_sula_atual + 1))), dict(id='aux-grp', positions=list(range(1, pol.depth_grupos + 1))), dict(id='aux-lib', positions=list(range(1, pol.depth_libertadores + 1))),
               dict(id='aux-sula', positions=list(range(1, pol.depth_sula + 1))), dict(id='aux-reb', positions=[17, 18, 19, 20])]
        provas = mathematical_certainties(rows, [], restantes, aux, ['points'])
        derivadas = q.policy_certainties(rows, provas, pol)
        self.assertEqual(derivadas[GREMIO][q.SULA]["value"], 0)                    # finalista: nunca Sul-Americana
        self.assertEqual(derivadas[GREMIO][q.PRE]["value"], 0)
        self.assertEqual(derivadas[GREMIO][q.GROUPS]["value"], 1)                  # só pode ficar em 15º–16º: não pode mais cair
        self.assertEqual(derivadas[19][q.GROUPS]["value"], 0)                      # lanterna: sem Libertadores, pré nem Sul-Americana
        self.assertEqual(derivadas[19][q.PRE]["value"], 0)
        self.assertEqual(derivadas[19][q.SULA]["value"], 0)
        self.assertEqual(derivadas[0][q.GROUPS]["value"], 1)                       # líder garantido entre os 4 primeiros
        self.assertEqual(derivadas[0][q.SULA]["value"], 0)
        # 5º colocado (57, nada mais a jogar para os de baixo): garantido no top 6 => Sul-Americana provada em 0%, mas grupos x pré sem prova
        self.assertEqual(derivadas[4][q.SULA]["value"], 0)
        self.assertNotIn(q.GROUPS, derivadas[4])
        self.assertNotIn(q.PRE, derivadas[4])
        # 7º colocado (51): fora do top 6 garantido, então não há prova de que fica fora da Sul-Americana
        self.assertNotIn(q.SULA, derivadas[6])
        # 8º colocado em diante (50): pior posição das vagas é o 7º, então nem grupos nem preliminar
        # 7º colocado: pode chegar à preliminar, mas NUNCA à fase de grupos (que só vai até o 5º sem campeão continental)
        self.assertEqual(derivadas[6][q.GROUPS]["value"], 0)
        self.assertEqual(derivadas[12][q.GROUPS]["value"], 0)


class ProfundidadeDeGruposTests(SimpleTestCase):
    """`depth_grupos` é o limite usado para provar 0% de fase de grupos; precisa valer em TODA tabela possível (amostragem)."""

    def test_nenhuma_tabela_da_fase_de_grupos_alem_de_depth_grupos(self):
        rng = random.Random(5)
        for cont in ({}, {"libertadores_winner": "0"}, {"libertadores_winner": "0", "sudamericana_winner": "3"}):
            pol = q.QualificationPolicy(IDS, ["0", "1"] if False else [str(GREMIO), str(PALMEIRAS)], relegated=4, **cont)
            for _ in range(6000):
                ordem = list(range(20)); rng.shuffle(ordem)
                r = pol(ordem)
                for pos, clube in enumerate(ordem, start=1):
                    if pos > pol.depth_grupos and clube not in pol.finalists and clube not in pol.continental:
                        self.assertNotIn(clube, r[q.GROUPS], (cont, pos))
                    if pos > pol.depth_libertadores and clube not in pol.finalists and clube not in pol.continental:
                        self.assertNotIn(clube, r[q.PRE], (cont, pos))


def _nivel(r, c):
    """3 = grupos, 2 = preliminar, 1 = Sul-Americana, 0 = nada."""
    return 3 if c in r[q.GROUPS] else 2 if c in r[q.PRE] else 1 if c in r[q.SULA] else 0


class CascataTests(SimpleTestCase):
    ATHLETICO, BAHIA = 4, 5          # 5º e 6º colocados na tabela de hoje; ATLETICO (índice 6) é o 7º

    def _ordem_hoje(self, gremio_pos):
        """5º = Athletico, 6º = Bahia, 7º = Atlético-MG; os demais preenchem o resto; Palmeiras em 2º."""
        fixos = {1: PALMEIRAS, 4: self.ATHLETICO, 5: self.BAHIA, 6: ATLETICO, gremio_pos - 1: GREMIO}
        resto = iter(c for c in range(20) if c not in fixos.values())
        return [fixos[k] if k in fixos else next(resto) for k in range(20)]

    # (a) monotonicidade: dentro do mesmo cenário, piorar de posição nunca melhora a vaga
    def test_monotonicidade_da_vaga_conforme_a_posicao_piora(self):
        rng = random.Random(11)
        for redistribuicao in ("cascata",):
            for _ in range(1500):
                ordem = list(range(20))
                rng.shuffle(ordem)
                pal, atl = rng.choice([None, str(PALMEIRAS)]), rng.choice([None, str(ATLETICO)])
                pol = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], libertadores_winner=pal, sudamericana_winner=atl, redistribution=redistribuicao)
                r = pol(ordem)
                excluidos = {GREMIO, PALMEIRAS} | {int(x) for x in (pal, atl) if x}       # vagas que não dependem da posição
                niveis = [_nivel(r, c) for c in ordem if c not in excluidos and c not in ordem[16:]]
                self.assertEqual(niveis, sorted(niveis, reverse=True), (ordem, pal, atl))

    def test_monotonicidade_das_probabilidades_na_simulacao(self):
        pontos = [80 - 4 * i for i in range(20)]
        pontos[PALMEIRAS], pontos[GREMIO] = 74, 41
        rows = [_linha(p) for p in pontos]
        restantes = [(h, a) for h in range(20) for a in range(20) if h != a][:60]
        v = simulate(rows, [], restantes, qualification_columns(20), ['points', 'wins', 'goal_diff'], simulations=400, seed=5, resolver=politica())[0]
        tabela = sorted((i for i in range(20) if i not in (GREMIO, PALMEIRAS)), key=lambda i: -pontos[i])
        for coluna in ((q.GROUPS,), (q.GROUPS, q.PRE), (q.GROUPS, q.PRE, q.SULA)):
            seq = [sum(v[i].get(c, 0) for c in coluna) for i in tabela]
            for melhor, pior in zip(seq, seq[1:]):
                self.assertGreaterEqual(melhor + 0.03, pior, (coluna, seq))            # tolerância de amostragem (400 simulações)

    # (b) somas coerentes com o número de vagas de cada cenário
    def test_somas_por_cenario(self):
        for pos, pal, atl in itertools.product(range(1, 21), (None, str(PALMEIRAS)), (None, str(ATLETICO))):
            r = politica(libertadores_winner=pal, sudamericana_winner=atl)(ordem_com(pos))
            c = (pal is not None) + (atl is not None)
            self.assertEqual(len(r[q.GROUPS]) + len(r[q.PRE]), 7 + c, (pos, pal, atl))
            self.assertEqual(len(r[q.SULA]), 6)
            self.assertEqual(len(r['zone-3']), 4)
            if c == 0:
                self.assertEqual((len(r[q.GROUPS]), len(r[q.PRE])), (5, 2), pos)      # base: 4 da tabela + Grêmio/devolvida; 2 preliminares

    # (c) o caso do Athletico (5º) e do Bahia (6º), antes (literal) e depois (cascata)
    def test_athletico_e_bahia_antes_e_depois_com_gremio_rebaixado(self):
        ordem = self._ordem_hoje(gremio_pos=17)
        antes = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], redistribution="literal", devolve_rebaixado=True)(ordem)
        depois = politica()(ordem)
        self.assertIn(self.ATHLETICO, antes[q.PRE])           # inversão da leitura literal: o 5º fica só na preliminar...
        self.assertIn(self.BAHIA, antes[q.GROUPS])            # ...e o 6º vai à fase de grupos
        self.assertIn(self.ATHLETICO, depois[q.GROUPS])       # cascata: o 5º sobe a grupos
        self.assertIn(self.BAHIA, depois[q.PRE])
        self.assertIn(ATLETICO, depois[q.PRE])                # 6º e 7º na preliminar
        self.assertNotIn(GREMIO, depois[q.GROUPS] | depois[q.PRE])

    def test_padrao_atual_gremio_rebaixado_nao_abre_vaga_para_outros(self):
        """Decisão de 25/11/2026: por ora só existem as vagas do 5º e do 6º. Rebaixamento do Grêmio não devolve a vaga (o cenário ainda não existe)."""
        ordem = self._ordem_hoje(gremio_pos=17)
        r = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)])(ordem)           # devolve_rebaixado=False (padrão)
        self.assertEqual(r[q.GROUPS], set(ordem[:4]))                                  # G4 apenas
        self.assertEqual(r[q.PRE], {self.ATHLETICO, self.BAHIA})                       # 5º e 6º
        self.assertNotIn(ATLETICO, r[q.GROUPS] | r[q.PRE])                              # 7º não ganha vaga
        self.assertNotIn(GREMIO, r[q.GROUPS] | r[q.PRE])                                # rebaixado: sem vaga, e ela não vai a mais ninguém

    def test_padrao_atual_gremio_nao_desloca_a_sula(self):
        """Grêmio (não cai) terminando em 10º: a Sul-Americana continua sendo do 7º ao 12º, sem pular o Grêmio. Só com o deslocamento ligado ela desce ao 13º."""
        ordem = self._ordem_hoje(gremio_pos=10)
        atual = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)])(ordem)
        self.assertEqual(atual[q.SULA], set(ordem[6:12]))
        ligado = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], finalista_desloca_sula=True)(ordem)
        self.assertEqual(ligado[q.SULA], set(ordem[6:13]) - {GREMIO})
        rebaixado = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)])(self._ordem_hoje(gremio_pos=17))
        self.assertEqual(rebaixado[q.SULA], set(self._ordem_hoje(gremio_pos=17)[6:12]))   # se ele cai, a Sul-Americana é a mesma

    def test_com_gremio_na_serie_a_cascata_e_literal_coincidem_no_cenario_base(self):
        ordem = self._ordem_hoje(gremio_pos=15)
        a = q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], redistribution="literal", devolve_rebaixado=True)(ordem)
        b = politica()(ordem)
        self.assertEqual(a, b)                                # 5º e 6º na preliminar, Grêmio em grupos: as duas leituras concordam

    def test_palmeiras_campeao_da_libertadores_cascata(self):
        ordem = self._ordem_hoje(gremio_pos=15)               # Palmeiras em 2º
        r = politica(libertadores_winner=str(PALMEIRAS))(ordem)
        sem_pal = [c for c in ordem if c != PALMEIRAS]
        self.assertTrue({sem_pal[0], sem_pal[1], sem_pal[2], sem_pal[3]} <= r[q.GROUPS])      # os 4 melhores sem o Palmeiras vão a grupos
        self.assertEqual(r[q.PRE], {sem_pal[4], sem_pal[5]})                                    # e os dois seguintes à preliminar

    def test_redistribuicao_invalida_e_recusada(self):
        with self.assertRaises(ValueError):
            q.QualificationPolicy(IDS, [str(GREMIO), str(PALMEIRAS)], redistribution="outra")


class VersaoDaRegraTests(SimpleTestCase):
    def test_versao_da_regra_entra_na_impressao_digital_do_cache(self):
        # A projeção guardada no banco só é reaproveitada se a impressão digital coincidir; ela inclui RULES_VERSION.
        import inspect
        from . import season_forecast
        self.assertIn("qualification.RULES_VERSION", inspect.getsource(season_forecast.forecast))
        self.assertTrue(q.RULES_VERSION.endswith("cascata"))


class PiorPosicaoPorCombinacaoTests(SimpleTestCase):
    def test_athletico_limites_existentes_e_vagas_consideram_bahia_atletico(self):
        from apps.predictions.season_forecast import mathematical_certainties, refine_with_fixtures
        # Athletico 57/16, Bahia 54/14 e Atlético-MG 52/14: os dois últimos
        # se enfrentam. Não podem ambos superar o Athletico, mesmo se perder tudo.
        rows = [dict(points=p, wins=w) for p, w in
                [(80, 24), (74, 21), (66, 20), (63, 18), (57, 16),
                 (54, 14), (52, 14), (0, 0), (0, 0), (0, 0)]]
        remaining = [(4, 7), (8, 4), (5, 9), (5, 6), (6, 7)]
        columns = [dict(id='champion', positions=[1]),
                   dict(id='aux-top4', positions=[1, 2, 3, 4]),
                   dict(id='aux-gar', positions=list(range(1, 7))),
                   dict(id='aux-reb', positions=[7, 8, 9, 10])]
        proofs = mathematical_certainties(rows, [], remaining, columns, ['points', 'wins'])
        self.assertEqual(proofs[4]['champion']['worst_position'], 7)
        refine_with_fixtures(rows, remaining, columns, proofs, ['points', 'wins'])
        self.assertEqual(proofs[4]['aux-gar']['value'], 1)
        for proof in proofs[4].values():
            self.assertEqual((proof['best_position'], proof['worst_position']), (4, 6))
            self.assertNotIn('7º', proof['reason'])
        policy = q.QualificationPolicy([str(i) for i in range(10)], ['1', '9'])
        derived = q.policy_certainties(rows, proofs, policy)[4][q.SULA]
        self.assertEqual(derived['value'], 0)
        self.assertEqual((derived['best_position'], derived['worst_position']), (4, 6))
        self.assertIn('4º e 6º', derived['reason'])

    def test_clube_so_cai_se_combinacoes_improvaveis_acontecem(self):
        from apps.predictions.season_forecast import worst_position_by_fixtures
        # 5 clubes; o alvo (0) tem 45 e perde tudo; os dois de baixo (3,4) estão muito atrás e jogam entre si
        rows = [dict(points=p, wins=w) for p, w in [(45, 12), (46, 12), (44, 11), (30, 8), (20, 5)]]
        self.assertEqual(worst_position_by_fixtures(rows, [(0, 3), (1, 2), (3, 4)], 0), 3)   # os 2 clubes de baixo nunca o alcançam
        # se os clubes que o ameaçam jogam entre si, só um deles pode somar contra o alvo
        rows2 = [dict(points=p, wins=w) for p, w in [(45, 12), (43, 10), (43, 10), (46, 12)]]
        pior = worst_position_by_fixtures(rows2, [(1, 2), (0, 3)], 0)                          # 3 vence o alvo; 1 x 2 divide
        self.assertEqual(pior, 3)                                                              # 3 e (1 ou 2) acima, o outro abaixo; 1 empate 44<45

    def test_melhor_posicao_e_provas_de_coluna_por_combinacao(self):
        from apps.predictions.season_forecast import best_position_by_fixtures, refine_with_fixtures
        # alvo 0 (40 pts) vence o único jogo = 43; 1 e 2 (44 e 44) já estão à frente e jogam entre si
        rows = [dict(points=p, wins=w) for p, w in [(40, 10), (44, 11), (44, 11), (20, 5)]]
        rem = [(0, 3), (1, 2)]
        self.assertEqual(best_position_by_fixtures(rows, rem, 0), 3)           # 1 e 2 já estão à frente (44 > 43)
        provas = [{} for _ in rows]
        refine_with_fixtures(rows, rem, [dict(id='top1', positions=[1])], provas, ['points', 'wins'])
        self.assertEqual(provas[0]['top1']['value'], 0)                        # não pode ser 1º
        self.assertEqual(provas[3].get('top1', {}).get('value'), 0)
