from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.exceptions import ValidationError
from apps.accounts.models import Profile
from apps.billing.models import Plan, PlanFeature, Subscription, TackleTransaction
from apps.catalog import models as c
from apps.content.models import Article
from apps.sofascore.models import TrackedLeague, ApiCache
from apps.sofascore.season_forecast import forecast
from .models import SavedStudy, SportsWatch, SportsNotice, CommunityEntry
from .access import FEATURES
from .community import publish_round, submit, reconcile, result_points, close_season
from .worker import process_watch


@override_settings(CATALOG_ALLOWED_SEASONS=None, HONOR_LEAGUE_ENABLED=True)
class StudioTests(TestCase):
    def setUp(self):
        cache.clear()
        User = get_user_model()
        self.user = User.objects.create_user(email='studio@example.com', password='test')
        self.other = User.objects.create_user(email='other@example.com', password='test')
        self.staff = User.objects.create_superuser(email='staff@example.com', password='test')
        for user in (self.user, self.other, self.staff):
            Profile.objects.create(user=user, name='Participante', username=f'p{user.pk.hex[:8]}')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.plan = Plan.objects.get(slug='premium')
        for key in FEATURES:
            PlanFeature.objects.get_or_create(plan=self.plan, feature_key=key)
        self.competition = c.Competition.objects.create(name='Estudo', sofascore_id=999, format_config={'round_robin_legs': 2, 'tiebreak_criteria': ['points', 'goal_diff']})
        self.season = c.Season.objects.create(competition=self.competition, name='2026', year_start=2026, year_end=2026, sofascore_id=888)
        self.league = TrackedLeague.objects.create(name='Estudo', tournament_id=999, season_id=888, slug='estudo')
        self.home = c.Team.objects.create(name='Mandante', sofascore_id=100)
        self.away = c.Team.objects.create(name='Visitante', sofascore_id=101)
        self.game = c.Match.objects.create(competition=self.competition, season=self.season, home_team=self.home, away_team=self.away,
             home_team_name='Mandante', away_team_name='Visitante', date=timezone.now()+timedelta(hours=1), status='scheduled', sofascore_id=123)
        self.params = {'entities': [str(self.home.pk)], 'kind': 'teams', 'metric': 'goals_for'}

    def premium(self, user=None):
        return Subscription.objects.create(user=user or self.user, plan=self.plan, status='active', expires_at=timezone.now()+timedelta(days=3))

    def test_options_scope_seasons_and_entities_to_competition_and_type(self):
        cup = c.Competition.objects.create(name='Copa teste', format='copa')
        edition = c.Season.objects.create(competition=cup, name='26/27', year_start=2026, year_end=2027)
        old = c.Season.objects.create(competition=cup, name='25/26', year_start=2025, year_end=2026)
        team = c.Team.objects.create(name='Time da copa')
        for season in (edition, old):
            c.Match.objects.create(competition=cup, season=season, home_team=team, away_team=self.away,
                                   date=timezone.now(), status='finished')
        self.assertEqual([s['id'] for s in self.client.get('/api/studio/options/').data['seasons']],
                         ['2026/2027', '2026', '2025/2026'])
        data = self.client.get('/api/studio/options/', {'competition_type': 'copa', 'competition': str(cup.pk)}).data
        self.assertEqual([str(row['id']) for row in data['competitions']], [str(cup.pk)])
        self.assertEqual([row['name'] for row in data['seasons']], ['2026/2027', '2025/2026'])
        self.assertEqual({str(row['id']) for row in data['entities']}, {str(team.pk), str(self.away.pk)})
        # Season format overrides the competition default in both options and actual analysis.
        edition.format = 'misto'
        edition.save()
        data = self.client.get('/api/studio/options/', {'competition_type': 'misto', 'competition': str(cup.pk)}).data
        self.assertEqual([row['id'] for row in data['seasons']], ['2026/2027'])
        from .analysis import query_matches
        self.assertEqual(query_matches({'competition_type': 'misto'}).count(), 1)
        self.assertEqual(query_matches({'competition_type': 'copa'}).count(), 1)
        bad = self.client.get('/api/studio/options/', {'competition': str(self.competition.pk), 'season': str(edition.pk)})
        self.assertEqual(bad.status_code, 200)
        self.assertIsNone(bad.data['selected_competition'])
        self.assertEqual({str(e['id']) for e in bad.data['entities']}, {str(team.pk), str(self.away.pk)})
        self.assertEqual(self.client.get('/api/studio/options/', {'competition': 'invalid'}).status_code, 400)

    def test_shared_season_periods_filter_all_competitions_and_persist_in_studies_and_watches(self):
        self.premium()
        self.finish()
        from .analysis import AnalysisInput, query_matches
        from .seasons import season_key
        competitions = [self.competition, c.Competition.objects.create(name='Outro campeonato')]
        for start, end in ((2026, 2026), (2026, 2027), (2020, 2020), (2032, 2033)):
            for competition in competitions:
                if competition == self.competition and start == end == 2026:
                    continue
                season = c.Season.objects.create(competition=competition, name=f'{start % 100}/{end % 100}', year_start=start, year_end=end)
                c.Match.objects.create(competition=competition, season=season, home_team=self.home, away_team=self.away,
                                       date=timezone.now(), status='finished', home_score=3, away_score=0)
        data = self.client.get('/api/studio/options/').data
        self.assertEqual([s['id'] for s in data['seasons']], ['2032/2033', '2026/2027', '2026', '2020'])
        for period in ('2026', '2026/2027', '2020', '2032/2033'):
            self.assertEqual(query_matches({'season': period}).count(), 2)
            options = self.client.get('/api/studio/options/', {'season': period}).data
            self.assertEqual(len(options['competitions']), 2)
            result = self.client.post('/api/studio/analysis/', {**self.params, 'season': period}, format='json')
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.data['profiles'][0]['matches'], 2)
        legacy = AnalysisInput(data={**self.params, 'season': str(self.season.pk)})
        self.assertTrue(legacy.is_valid(), legacy.errors)
        self.assertEqual(legacy.validated_data['season'], '2026')
        self.assertEqual(query_matches(legacy.validated_data).count(), 2)
        saved = self.client.post('/api/studio/studies/', {'title': 'Ano compartilhado', 'config': {**self.params, 'season': '2026'}}, format='json')
        self.assertEqual(saved.status_code, 201)
        self.assertEqual(saved.data['config']['season'], '2026')
        watch = self.client.post('/api/studio/watches/', {'kind': 'finished', 'team': str(self.home.pk), 'season': '2026'}, format='json')
        self.assertEqual(watch.status_code, 201, watch.data)
        self.assertEqual(watch.data['season'], '2026')
        stored = SportsWatch.objects.get(pk=watch.data['id'])
        self.assertEqual(season_key(stored.season), '2026')
        process_watch(stored.pk)
        stored.refresh_from_db()
        self.assertEqual(len([k for k in stored.seen if k != '_initialized']), 2)
        for invalid in ('2026/2025', '2026/2026', '2026/27', '0000', 'oops'):
            self.assertEqual(self.client.get('/api/studio/options/', {'season': invalid}).status_code, 400)

    def test_unlimited_profiles_complete_season_and_cross_competition_scopes(self):
        self.premium()
        self.finish()
        teams = [c.Team(name=f'Time adicional {i:02d}') for i in range(65)]
        c.Team.objects.bulk_create(teams)
        c.Match.objects.bulk_create([
            c.Match(competition=self.competition, season=self.season, home_team=team, away_team=self.away,
                    status='finished', home_score=1, away_score=0, date=timezone.now()-timedelta(days=i+1))
            for i, team in enumerate(teams)
        ])
        data = self.client.get('/api/studio/options/', {'season': '2026', 'competition': str(self.competition.pk)}).data
        self.assertEqual(len(data['entities']), 67)
        result = self.client.post('/api/studio/analysis/', {**self.params, 'entities': [str(t.pk) for t in teams], 'last_matches': None}, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(len(result.data['profiles']), 65)
        self.assertTrue(all(p['matches'] == 1 for p in result.data['profiles']))
        # Whole-season mode includes more than the former 100-game sample ceiling.
        c.Match.objects.bulk_create([
            c.Match(competition=self.competition, season=self.season, home_team=self.home, away_team=self.away,
                    status='finished', home_score=2, away_score=1, date=timezone.now()-timedelta(days=i+100))
            for i in range(105)
        ])
        foreign = c.Competition.objects.create(name='Liga de outro país')
        edition = c.Season.objects.create(competition=foreign, name='2026', year_start=2026, year_end=2026)
        outsider = c.Team.objects.create(name='Time de outro país')
        c.Match.objects.create(competition=foreign, season=edition, home_team=outsider, away_team=self.away,
                               status='finished', home_score=4, away_score=3, date=timezone.now())
        data = self.client.get('/api/studio/options/', {'season': '2026', 'competition': str(self.competition.pk)}).data
        self.assertNotIn(str(outsider.pk), {str(e['id']) for e in data['entities']})
        result = self.client.post('/api/studio/analysis/', {
            **self.params, 'competition': str(foreign.pk), 'season': '2026', 'last_matches': None,
            'entities': [str(self.home.pk), str(outsider.pk)],
            'entity_scopes': {
                str(self.home.pk): {'competition': str(self.competition.pk), 'season': '2026'},
                str(outsider.pk): {'competition': str(foreign.pk), 'season': '2026'},
            },
        }, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual([p['matches'] for p in result.data['profiles']], [106, 1])
        result = self.client.post('/api/studio/analysis/', {
            'kind': 'competitions', 'entities': [str(self.competition.pk), str(foreign.pk)],
            'season': '2026', 'metric': 'goals_total', 'last_matches': None,
        }, format='json')
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual([p['matches'] for p in result.data['profiles']], [171, 1])
        totals = [{m['key']: m for m in p['metrics']} for p in result.data['profiles']]
        self.assertEqual(totals[0]['goals_total']['total'], 383)
        self.assertEqual(totals[1]['goals_total']['average'], 7)
        data = self.client.get('/api/studio/options/', {'kind': 'competitions', 'season': '2026'}).data
        self.assertEqual({str(e['id']) for e in data['entities']}, {str(self.competition.pk), str(foreign.pk)})

    def round(self):
        return publish_round(title='Rodada', month=timezone.localtime(self.game.date).strftime('%Y-%m'), match_ids=[self.game.pk], published=True)

    def finish(self, home=2, away=1):
        self.game.status, self.game.home_score, self.game.away_score = 'finished', home, away
        self.game.save()

    def test_free_expired_disabled_feature_and_owner_isolation(self):
        self.assertEqual(self.client.post('/api/studio/analysis/', self.params, format='json').status_code, 403)
        subscription = self.premium()
        self.assertEqual(self.client.post('/api/studio/analysis/', self.params, format='json').status_code, 200)
        row = SavedStudy.objects.create(user=self.other, title='Privado', config=self.params)
        self.assertEqual(self.client.get(f'/api/studio/studies/{row.pk}/').status_code, 404)
        self.assertEqual(self.client.patch(f'/api/studio/studies/{row.pk}/', {'title': 'roubo'}).status_code, 404)
        subscription.expires_at = timezone.now()-timedelta(seconds=1)
        subscription.save()
        self.assertEqual(self.client.post('/api/studio/analysis/', self.params, format='json').status_code, 403)
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.post('/api/studio/analysis/', self.params, format='json').status_code, 200)

    def test_editorial_paywall_redacts_all_private_content(self):
        article = Article.objects.create(slug='premium-test', title='Análise', is_premium=True, status='publicado', published_at=timezone.now(), content='SEGREDO', metrics={'secreto': 3}, confidence_level=80)
        response = self.client.get(f'/api/content/articles/{article.slug}/')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('SEGREDO', str(response.data))
        self.assertIsNone(response.data['metrics'])
        self.assertIsNone(response.data['confidence_level'])
        self.premium()
        self.assertEqual(self.client.get(f'/api/content/articles/{article.slug}/').data['content'], 'SEGREDO')

    def test_analysis_averages_and_reports_do_not_invent_missing_stats(self):
        self.premium()
        self.finish()
        result = self.client.post('/api/studio/analysis/', self.params, format='json')
        self.assertEqual(result.status_code, 200)
        metrics = {m['key']: m for m in result.data['profiles'][0]['metrics']}
        self.assertEqual(metrics['goals_for']['average'], 2)
        self.assertNotIn('expectedGoals', metrics)
        self.assertEqual(self.client.post('/api/studio/report/?export=csv', self.params, format='json').status_code, 200)
        report = self.client.post('/api/studio/report/?export=html', self.params, format='json')
        self.assertContains(report, 'Imprimir / salvar PDF')
        from .views import safe_cell
        self.assertEqual(safe_cell(' =IMPORTDATA(x)'), "' =IMPORTDATA(x)")

    def test_new_league_gate_cannot_be_bypassed_by_free_or_premium(self):
        self.premium()
        with override_settings(HONOR_LEAGUE_ENABLED=False):
            self.assertFalse(self.client.get('/api/studio/capabilities/').data['league_enabled'])
            self.assertEqual(self.client.get('/api/studio/rounds/').status_code, 403)
            self.client.force_authenticate(self.staff)
            self.assertEqual(self.client.get('/api/studio/rounds/').status_code, 200)

    def test_enabled_league_available_without_subscription_or_review_reference(self):
        row = self.round()
        with override_settings(HONOR_LEAGUE_REVIEW_REFERENCE=''):
            self.assertTrue(self.client.get('/api/studio/capabilities/').data['league_enabled'])
            self.assertEqual(self.client.get('/api/studio/rounds/').status_code, 200)
            response = self.client.post('/api/studio/entries/', {'fixture': str(row.fixtures.get().pk), 'home_score': 1, 'away_score': 0}, format='json')
            self.assertEqual(response.status_code, 201, response.data)
            self.client.force_authenticate(user=None)
            self.assertEqual(self.client.get('/api/studio/rounds/').status_code, 200)

    def test_same_free_scoring_five_total_and_idempotent_corrections(self):
        row = self.round()
        fixture = row.fixtures.get()
        submit(self.user, fixture.pk, 2, 1)
        self.premium(self.other)
        submit(self.other, fixture.pk, 3, 1)
        self.finish()
        reconcile(row.season)
        reconcile(row.season)
        self.assertEqual(CommunityEntry.objects.get(user=self.user).points, 5)
        self.assertEqual(CommunityEntry.objects.get(user=self.other).points, 3)
        self.assertEqual(row.season.grupos.get().membros.get(user=self.user).pontos, 5)
        self.finish(0, 0)
        reconcile(row.season)
        self.assertEqual(CommunityEntry.objects.get(user=self.user).points, 0)
        self.assertEqual(TackleTransaction.objects.count(), 0)
        self.assertEqual(result_points(1, 1, 0, 0), 3)

    def test_entries_hidden_until_each_kickoff_and_locked_when_live(self):
        row = self.round()
        fixture = row.fixtures.get()
        submit(self.other, fixture.pk, 2, 1)
        path = f'/api/studio/rounds/{row.pk}/predictions/'
        self.assertEqual(self.client.get(path).data, [])
        self.game.status = 'live'
        self.game.save()
        self.assertEqual(len(self.client.get(path).data), 1)
        with self.assertRaises(ValidationError):
            submit(self.user, fixture.pk, 2, 1)

    def test_postponement_never_reopens_original_deadline_and_round_immutable(self):
        row = self.round()
        fixture = row.fixtures.get()
        fixture.lock_at = timezone.now()-timedelta(minutes=1)
        fixture.save()
        self.game.date += timedelta(days=1)
        self.game.save()
        with self.assertRaises(ValidationError):
            submit(self.user, fixture.pk, 1, 0)
        with self.assertRaises(ValidationError):
            publish_round(instance=row, title='Outra', month=timezone.localtime(self.game.date).strftime('%Y-%m'), match_ids=[self.game.pk], published=True)
        with self.assertRaises(ValidationError):
            close_season(row.season)

    def test_cancelled_or_unverified_games_have_no_award(self):
        row = self.round()
        fixture = row.fixtures.get()
        submit(self.user, fixture.pk, 0, 0)
        with patch('apps.studio.community.match_header', return_value={'status': {'type': 'canceled'}}):
            reconcile(row.season)
        self.assertIsNone(CommunityEntry.objects.get().points)
        self.finish(0, 0)
        self.game.source_coverage = {'result_verified': False}
        self.game.save()
        reconcile(row.season)
        self.assertIsNone(CommunityEntry.objects.get().points)

    def test_final_alert_transition_deduplicated_and_expiry_stops_processing(self):
        subscription = self.premium()
        watch = SportsWatch.objects.create(user=self.user, kind='finished', team=self.home)
        process_watch(watch.pk)
        self.finish()
        process_watch(watch.pk)
        process_watch(watch.pk)
        self.assertEqual(SportsNotice.objects.count(), 1)
        self.client.force_authenticate(self.other)
        self.premium(self.other)
        self.assertEqual(self.client.get(f'/api/studio/notices/{SportsNotice.objects.get().pk}/').status_code, 404)
        subscription.expires_at = timezone.now()-timedelta(days=1)
        subscription.save()
        watch.seen = {}
        watch.save()
        with patch('apps.studio.worker.match_header', side_effect=AssertionError('Expired watches must not run')):
            process_watch(watch.pk)

    def test_scenario_isolated_from_official_cache_and_results(self):
        ApiCache.objects.create(cache_key='standings:999:888', kind='standings', fetched_at=timezone.now(), payload=[{'rows': [dict(position=i+1, team={'id': t.sofascore_id, 'name': t.name}, matches=0, points=0, wins=0, scoresFor=0, scoresAgainst=0) for i, t in enumerate((self.home, self.away))]}])
        official = forecast(self.league)
        stored = ApiCache.objects.get(cache_key='season-forecast:v4:999:888').payload
        hypothetical = forecast(self.league, scenario_scores={str(self.game.pk): [2, 0]}, persist=False)
        self.assertTrue(hypothetical['available'])
        self.assertEqual(hypothetical['remaining_matches'], 1)
        self.assertEqual(hypothetical['table'][0]['points'], 3)
        self.assertEqual(ApiCache.objects.get(cache_key='season-forecast:v4:999:888').payload, stored)
        self.game.refresh_from_db()
        self.assertEqual(self.game.status, 'scheduled')
        self.assertEqual(forecast(self.league)['teams'], official['teams'])
        with self.assertRaises(ValidationError):
            forecast(self.league, scenario_scores={'foreign': [0, 0]}, persist=False)

    def test_scenario_fixture_list_hides_played_pairs_and_old_duplicates(self):
        # Remarcação: o mesmo confronto já disputado continua "agendado" com data antiga; e uma duplicata mais antiga do jogo ainda a disputar.
        def jogo(home, away, status, days, sid):
            return c.Match.objects.create(competition=self.competition, season=self.season, home_team=home, away_team=away, home_team_name=home.name,
                                          away_team_name=away.name, date=timezone.now()+timedelta(days=days), status=status, sofascore_id=sid,
                                          home_score=1 if status == 'finished' else 0, away_score=0)
        jogo(self.away, self.home, 'finished', -10, 201)
        velho = jogo(self.away, self.home, 'scheduled', -40, 202)     # confronto já disputado, resto de remarcação
        antigo = jogo(self.home, self.away, 'scheduled', 5, 203)      # duplicata do jogo restante (self.game)
        data = self.client.get('/api/studio/options/', {'league': 'estudo'}).data
        ids = [f['id'] for f in data['fixtures']]
        self.assertNotIn(str(velho.pk), ids)
        self.assertEqual(len(ids), 1)
        self.assertEqual(len(data['fixtures']), 1)
        # Todo jogo oferecido é aceito pela projeção.
        ApiCache.objects.create(cache_key='standings:999:888', kind='standings', fetched_at=timezone.now(), payload=[{'rows': [dict(position=i+1, team={'id': t.sofascore_id, 'name': t.name}, matches=1, points=3 if i else 0, wins=int(bool(i)), scoresFor=1 if i else 0, scoresAgainst=0 if i else 1) for i, t in enumerate((self.home, self.away))]}])
        self.assertTrue(forecast(self.league, scenario_scores={str(ids[0]): [1, 1]}, persist=False)['available'])

    def test_staff_can_prepare_publish_and_read_round_without_public_activation(self):
        self.client.force_authenticate(self.staff)
        with override_settings(HONOR_LEAGUE_ENABLED=False):
            values = {'title': 'Preparação', 'month': timezone.localtime(self.game.date).strftime('%Y-%m'), 'matches': [str(self.game.pk)], 'published': False}
            created = self.client.post('/api/studio/rounds/', values, format='json')
            self.assertEqual(created.status_code, 201, created.data)
            values['published'] = True
            updated = self.client.put(f'/api/studio/rounds/{created.data["id"]}/', values, format='json')
            self.assertEqual(updated.status_code, 200, updated.data)
            self.assertEqual(updated.data['fixtures'][0]['catalog_id'], str(self.game.pk))
            self.client.force_authenticate(self.user)
            self.assertEqual(self.client.get('/api/studio/rounds/').status_code, 403)

    def test_result_totals_close_honorary_month_without_tokens_even_if_legacy_returns(self):
        row = self.round()
        fixture = row.fixtures.get()
        submit(self.user, fixture.pk, 2, 1)
        self.finish()
        row.season.data_fim = timezone.now()-timedelta(seconds=1)
        row.season.save()
        with override_settings(LEGACY_GAME_FEATURES_ENABLED=True):
            result = close_season(row.season)
        self.assertEqual(result['recompensas'], 0)
        self.assertEqual(row.season.titulos.get(user=self.user).tipo, 'campeao')
        self.assertEqual(TackleTransaction.objects.count(), 0)
        with self.assertRaises(ValidationError):
            close_season(row.season)

    def test_metric_alert_requires_samples_and_only_notifies_new_crossing(self):
        self.premium()
        watch = SportsWatch.objects.create(user=self.user, kind='metric', team=self.home, metric_key='goals_for', threshold=1, min_samples=1)
        process_watch(watch.pk)
        self.finish(2, 1)
        process_watch(watch.pk)
        process_watch(watch.pk)
        self.assertEqual(SportsNotice.objects.count(), 1)

    def test_live_scenario_preserves_confirmed_goals_and_does_not_double_count(self):
        ApiCache.objects.create(cache_key='standings:999:888', kind='standings', fetched_at=timezone.now(), payload=[{'rows': [dict(position=i+1, team={'id': t.sofascore_id, 'name': t.name}, matches=0, points=0, wins=0, scoresFor=0, scoresAgainst=0) for i, t in enumerate((self.home, self.away))]}])
        event = dict(id=123, homeTeam={'id': 100}, awayTeam={'id': 101}, homeScore={'current': 2}, awayScore={'current': 0},
                     tournament={'uniqueTournament': {'id': 999}}, season={'id': 888}, status={'type': 'inprogress', 'code': 7}, time={'played': 50})
        ApiCache.objects.create(cache_key='live', kind='live', fetched_at=timezone.now(), payload=[event])
        with self.assertRaises(ValidationError):
            forecast(self.league, scenario_scores={str(self.game.pk): [1, 0]}, persist=False)
        result = forecast(self.league, scenario_scores={str(self.game.pk): [2, 0]}, persist=False)
        self.assertEqual(result['live_matches'], 0)
        self.assertEqual(result['table'][0]['points'], 3)

    def test_published_game_cannot_be_selected_twice_in_same_month(self):
        self.round()
        with self.assertRaises(ValidationError):
            self.round()

    def test_lineup_alert_only_sends_on_publication_and_never_twice(self):
        self.premium()
        watch = SportsWatch.objects.create(user=self.user, kind='lineup', team=self.home)
        process_watch(watch.pk)
        ApiCache.objects.create(cache_key='event-lineups:123', kind='lineups', payload={'home': {'players': []}}, fetched_at=timezone.now())
        process_watch(watch.pk)
        process_watch(watch.pk)
        self.assertEqual(SportsNotice.objects.count(), 1)

    def test_tied_title_is_shared_and_crossing_promotion_cut_keeps_division(self):
        row = self.round()
        fixture = row.fixtures.get()
        submit(self.user, fixture.pk, 2, 1)
        submit(self.other, fixture.pk, 2, 1)
        group = row.season.grupos.get()
        config = group.divisao.config
        config.vagas_promocao, config.vagas_rebaixamento = 1, 0
        config.save()
        self.finish()
        row.season.data_fim = timezone.now()-timedelta(seconds=1)
        row.season.save()
        close_season(row.season)
        self.assertEqual(row.season.titulos.filter(tipo='campeao').count(), 2)
        self.assertEqual(group.membros.filter(resultado='mantido', posicao=1).count(), 2)
