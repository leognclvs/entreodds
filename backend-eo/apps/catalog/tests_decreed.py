"""Resultado decretado (W.O.) numa camada de LEITURA (H67): o jogo NÃO é disputado, mas entra na classificação; nada é escrito no banco."""
from datetime import timedelta
from pathlib import Path
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from . import decreed, models as c
from .serializers import MatchListSerializer
from .standings import aggregate_standings, compute_group_standings

WO_ID = 15832760


class PlayedAdministrativeResultTests(TestCase):
    def test_awarded_result_changes_table_and_h2h_while_preserving_played_data(self):
        from .standings import compute_h2h
        comp = c.Competition.objects.create(name='Bundesliga', sofascore_id=35)
        season = c.Season.objects.create(competition=comp, year_start=2024, year_end=2025, sofascore_id=63516)
        home = c.Team.objects.create(name='Union Berlin')
        away = c.Team.objects.create(name='Bochum')
        game = c.Match.objects.create(competition=comp, season=season, home_team=home, away_team=away,
                                      home_team_name=home.name, away_team_name=away.name, date=timezone.now(),
                                      sofascore_id=12499586, status='finished', home_score=1, away_score=1,
                                      home_xg=1.3, away_xg=.8)
        rows = {row.team_name: row for row in aggregate_standings([game])}
        self.assertEqual((rows[home.name].points, rows[away.name].points), (0, 3))
        self.assertEqual((rows[home.name].goals_for, rows[away.name].goals_for), (0, 2))
        self.assertEqual((rows[home.name].played, rows[away.name].played), (1, 1))
        self.assertEqual(rows[home.name].xg, 1.3)
        self.assertEqual(compute_h2h(home.name, away.name, [game])['pontos'], {home.name: 0, away.name: 3})
        game.refresh_from_db()
        self.assertEqual((game.home_score, game.away_score, game.status), (1, 1, 'finished'))
        self.assertIn('DFB', MatchListSerializer(game).data['walkover']['label'])
        from apps.sofascore.transform import head_to_head
        history = head_to_head([dict(id=12499586, homeTeam={'id': 2547}, awayTeam={'id': 2542},
                                    homeScore={'current': 1}, awayScore={'current': 1}, status={'type': 'finished'})],
                               2547, 2542, home.name, away.name)
        self.assertEqual(history['retrospecto']['pontos'], {home.name: 0, away.name: 3})
        self.assertEqual(history['partidas'][0]['home_score'], 1)


@override_settings(CATALOG_ALLOWED_SEASONS=None)
class DecreedTests(TestCase):
    """Grupo A com os resultados reais do Flamengo e do Independiente Medellín; o jogo abandonado fica `scheduled` 0 x 0, como no banco."""

    def setUp(self):
        cache.clear()
        self.now = timezone.now()
        self.comp = c.Competition.objects.create(name='Libertadores T', sofascore_id=384, format='misto')
        self.season = c.Season.objects.create(competition=self.comp, name='2026', year_start=2026, year_end=2026, sofascore_id=87760)
        self.t = {n: c.Team.objects.create(name=n, sofascore_id=100 + i) for i, n in enumerate(['Flamengo', 'Independiente Medellín', 'Estudiantes', 'Cusco FC'])}
        self.k = 0
        # Flamengo: C 0x2 F, F 4x1 M, E 1x1 F, F 1x0 E, F 3x0 C = 13 pts em 5 jogos; Medellín: L 1x4, W 2x0 C, W 1x0 E, D 1x1 C, L 1x3 E = 7 pts
        for h, a, hs, as_ in (('Cusco FC', 'Flamengo', 0, 2), ('Flamengo', 'Independiente Medellín', 4, 1), ('Estudiantes', 'Flamengo', 1, 1), ('Flamengo', 'Estudiantes', 1, 0),
                              ('Flamengo', 'Cusco FC', 3, 0), ('Independiente Medellín', 'Cusco FC', 2, 0), ('Independiente Medellín', 'Estudiantes', 1, 0),
                              ('Cusco FC', 'Independiente Medellín', 1, 1), ('Estudiantes', 'Independiente Medellín', 3, 1)):
            self.game(h, a, hs, as_)
        self.wo = c.Match.objects.create(competition=self.comp, season=self.season, home_team=self.t['Independiente Medellín'], away_team=self.t['Flamengo'],
                                         home_team_name='Independiente Medellín', away_team_name='Flamengo', home_score=0, away_score=0, status='scheduled', matchday=4,
                                         group_name='Group A', sofascore_id=WO_ID, date=self.now - timedelta(days=200),
                                         source_coverage={'provider_status': {'type': 'canceled', 'description': 'Abandoned'}})

    def game(self, h, a, hs, as_, xg=1.0):
        self.k += 1
        return c.Match.objects.create(competition=self.comp, season=self.season, home_team=self.t[h], away_team=self.t[a], home_team_name=h, away_team_name=a, home_score=hs,
                                      away_score=as_, status='finished', group_name='Group A', matchday=self.k, sofascore_id=900 + self.k, date=self.now - timedelta(days=300 - self.k),
                                      home_xg=xg, away_xg=xg)

    def finished(self):
        return list(c.Match.objects.filter(competition=self.comp, status='finished'))

    # -- leitura e apresentação ------------------------------------------------------------------------------------------------
    def test_label_and_payload(self):
        self.assertEqual(decreed.label(decreed.DECREED_RESULTS[WO_ID]), 'W.O. 3×0 (decisão da Conmebol)')
        payload = decreed.walkover_payload(WO_ID)
        self.assertEqual((payload['home_score'], payload['away_score'], payload['decided_on']), (0, 3, '2026-05-21'))
        self.assertIsNone(decreed.walkover_payload(1))

    def test_api_shows_walkover_instead_of_postponed_and_status_stays_scheduled(self):
        data = MatchListSerializer(self.wo).data
        self.assertEqual(data['status'], 'scheduled')
        self.assertFalse(data['postponed'])                                     # não é "Adiada"
        self.assertEqual(data['walkover']['label'], 'W.O. 3×0 (decisão da Conmebol)')
        self.assertEqual((data['home_score'], data['away_score']), (0, 0))      # a linha do banco não foi mexida
        rows = APIClient().get('/api/catalog/matches/').json()
        rows = rows.get('results', rows)
        self.assertTrue(any(r['walkover'] for r in rows if r['id'] == str(self.wo.pk)))

    def test_nothing_is_written_to_the_database(self):
        compute_group_standings(self.finished() + [self.wo])
        after = c.Match.objects.get(pk=self.wo.pk)
        self.assertEqual((after.status, after.home_score, after.away_score), ('scheduled', 0, 0))

    # -- classificação ---------------------------------------------------------------------------------------------------------
    def test_group_table_with_walkover(self):
        groups = compute_group_standings(self.finished() + [self.wo])
        table = {s.team_name: s for s in groups[0].standings}
        fla, med = table['Flamengo'], table['Independiente Medellín']
        # Flamengo: 13 pontos nos 5 jogos disputados + 3 do W.O. = 16 em 6 jogos (5 V, 1 E); Medellín: 7 pontos, 6 jogos, 6 gols pró e 11 contra
        self.assertEqual((fla.points, fla.played, fla.wins, fla.draws, fla.losses, fla.goals_for, fla.goals_against), (16, 6, 5, 1, 0, 14, 2))
        self.assertEqual((med.points, med.played, med.wins, med.draws, med.losses, med.goals_for, med.goals_against), (7, 6, 2, 1, 3, 6, 11))
        self.assertEqual(groups[0].standings[0].team_name, 'Flamengo')

    def test_walkover_does_not_dilute_per_game_averages(self):
        fla = {s.team_name: s for s in aggregate_standings(self.finished())}['Flamengo']
        self.assertEqual(fla.played, 6)
        self.assertEqual(fla.xg, 1.0)                                           # média dos 5 jogos disputados, e não 5 / 6

    def test_already_finished_decreed_match_is_not_counted_twice(self):
        c.Match.objects.filter(pk=self.wo.pk).update(status='finished', home_score=0, away_score=3)
        fla = {s.team_name: s for s in aggregate_standings(self.finished())}['Flamengo']
        self.assertEqual((fla.played, fla.points), (6, 16))                     # a fonte passou a trazer o resultado: vale uma vez só

    def test_other_group_or_season_is_not_touched(self):
        other = c.Season.objects.create(competition=self.comp, name='2027', year_start=2027, year_end=2027, sofascore_id=87999)
        c.Match.objects.create(competition=self.comp, season=other, home_team=self.t['Flamengo'], away_team=self.t['Cusco FC'], home_team_name='Flamengo', away_team_name='Cusco FC',
                               home_score=1, away_score=0, status='finished', group_name='Group A', sofascore_id=77001, date=self.now)
        fla = {s.team_name: s for s in aggregate_standings(list(c.Match.objects.filter(season=other, status='finished')))}['Flamengo']
        self.assertEqual((fla.played, fla.points), (1, 3))                      # o W.O. é da temporada 2026: não entra na 2027

    # -- exclusão das demais camadas (não é jogo disputado) ------------------------------------------------------------------
    def test_other_readers_never_see_the_walkover(self):
        from apps.studio.analysis import query_matches
        from apps.studio.highlights import _table
        from apps.studio.comparison import universe_params
        from apps.predictions import hibrido
        uq = universe_params({'competition': self.comp.pk, 'season': '2026', 'last_matches': None}, 'teams')
        ids = set(query_matches(uq).values_list('pk', flat=True))
        self.assertNotIn(self.wo.pk, ids)                                       # Studio: comparador, rankings, correlação, destaques (filtram `finished`)
        self.assertEqual(len(ids), 9)
        table, _ = _table(uq)
        self.assertEqual(table[str(self.t['Flamengo'].pk)]['games'], 5)         # 5 jogos disputados, não 6
        self.assertEqual(table[str(self.t['Flamengo'].pk)]['gf'], 11)           # os 3 gols do W.O. não entram
        lh, la, n = hibrido.lambdas_liga(self.comp.pk, self.now)                # médias de liga do híbrido: n = jogos disputados
        self.assertEqual(n, 9)

    def test_experiment_extraction_reads_only_finished_matches(self):
        # O extrator dos experimentos e do lacrado só lê partidas encerradas: o jogo `scheduled` nunca entra.
        src = (Path(__file__).resolve().parents[2] / 'experimentos' / 'extrair_dados.py').read_text(encoding='utf-8')
        self.assertIn('Match.objects.filter(status="finished")', src)
