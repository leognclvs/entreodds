from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from . import models as c
from .visibility import hide_superseded, hide_superseded_events


class HideSupersededTests(TestCase):
    def setUp(self):
        self.comp = c.Competition.objects.create(name="Brasileirão", sofascore_id=325)
        self.season = c.Season.objects.create(name="2026", competition=self.comp, sofascore_id=87678, year_start=2026, year_end=2026)
        self.a = c.Team.objects.create(name="A", sofascore_id=1)
        self.b = c.Team.objects.create(name="B", sofascore_id=2)
        self.d = c.Team.objects.create(name="D", sofascore_id=4)

    def make(self, sid, home, away, rnd, provider_type="notstarted", status="scheduled"):
        return c.Match.objects.create(competition=self.comp, season=self.season, home_team=home, away_team=away, matchday=rnd, date=timezone.now(),
                                      status=status, sofascore_id=sid, source_coverage={"provider_status": {"type": provider_type}})

    def test_postponed_with_rescheduled_twin_is_hidden_but_kept_in_database(self):
        old = self.make(1, self.a, self.b, 2, "postponed")
        new = self.make(2, self.a, self.b, 2, "finished", "finished")
        ids = set(hide_superseded(c.Match.objects.all()).values_list("pk", flat=True))
        self.assertEqual(ids, {new.pk})
        self.assertTrue(c.Match.objects.filter(pk=old.pk).exists())

    def test_duplicate_provider_ids_are_hidden_without_deleting_history(self):
        old = self.make(10, self.a, self.b, 2, 'finished', 'finished')
        new = self.make(11, self.a, self.b, 2, 'finished', 'finished')
        c.Match.objects.filter(pk=new.pk).update(date=old.date)
        self.assertEqual(list(hide_superseded(c.Match.objects.all()).values_list('pk', flat=True)), [new.pk])
        self.assertEqual(c.Match.objects.count(), 2)

    def test_canceled_is_treated_like_postponed(self):
        old = self.make(7, self.a, self.b, 2, "canceled")
        new = self.make(8, self.a, self.b, 2, "finished", "finished")
        self.assertEqual(set(hide_superseded(c.Match.objects.all()).values_list("pk", flat=True)), {new.pk})     # cancelada com remarcação: some
        lone = self.make(9, self.a, self.d, 6, "canceled")
        self.assertIn(lone.pk, set(hide_superseded(c.Match.objects.all()).values_list("pk", flat=True)))          # sem remarcação: continua visível
        self.assertTrue(c.Match.objects.filter(pk=old.pk).exists())                                                # nada é apagado

    def test_explicit_exception_list_keeps_a_cancellation_as_is(self):
        from unittest.mock import patch
        from apps.catalog import visibility
        old = self.make(10, self.a, self.b, 3, "canceled")
        new = self.make(11, self.a, self.b, 3, "finished", "finished")
        with patch.object(visibility, "_POSTPONED", visibility.Q(source_coverage__provider_status__type__in=visibility.POSTPONED_LIKE_TYPES) & ~visibility.Q(sofascore_id__in={10})):
            ids = set(visibility.hide_superseded(c.Match.objects.all()).values_list("pk", flat=True))
        self.assertEqual(ids, {old.pk, new.pk})                                                                    # cancelamento definitivo: não é adiada

    def test_postponed_without_new_date_stays_visible(self):
        lone = self.make(3, self.a, self.d, 5, "postponed")
        other = self.make(4, self.b, self.d, 5)
        self.assertEqual(set(hide_superseded(c.Match.objects.all()).values_list("pk", flat=True)), {lone.pk, other.pk})

    def test_public_list_hides_twin_but_staff_still_sees_everything(self):
        self.make(5, self.a, self.b, 2, "postponed")
        self.make(6, self.a, self.b, 2, "finished", "finished")
        public = APIClient().get("/api/catalog/matches/")
        rows = public.json().get("results", public.json())
        self.assertEqual(len(rows), 1)
        from django.contrib.auth import get_user_model
        admin = get_user_model().objects.create_superuser(email="adm@example.com", password="x")
        client = APIClient()
        client.force_authenticate(admin)
        every = client.get("/api/catalog/matches/").json()
        self.assertEqual(len(every.get("results", every)), 2)


class HideSupersededEventsTests(SimpleTestCase):
    def event(self, eid, status, rnd=2):
        return {"id": eid, "status": {"type": status}, "roundInfo": {"round": rnd}, "homeTeam": {"id": 1}, "awayTeam": {"id": 2},
                "tournament": {"uniqueTournament": {"id": 325}}, "season": {"id": 87678}}

    def test_stale_scheduled_copy_is_hidden_after_later_fixture_finished(self):
        old = {**self.event(1, 'notstarted'), 'startTimestamp': 100}
        played = {**self.event(2, 'finished'), 'startTimestamp': 200, 'homeScore': {'current': 2}, 'awayScore': {'current': 0}}
        self.assertEqual([e['id'] for e in hide_superseded_events([old, played])], [2])

    def test_future_replay_other_phase_and_incomplete_identity_are_preserved(self):
        played = {**self.event(1, 'finished'), 'startTimestamp': 200, 'homeScore': {'current': 2}, 'awayScore': {'current': 0}}
        replay = {**self.event(2, 'notstarted'), 'startTimestamp': 300}
        other_phase = {**self.event(3, 'notstarted'), 'startTimestamp': 100, 'roundInfo': {'round': 2, 'slug': 'final'}}
        incomplete = {**self.event(4, 'notstarted'), 'startTimestamp': 100, 'season': {}}
        rows = [played, replay, other_phase, incomplete]
        self.assertEqual([e['id'] for e in hide_superseded_events(rows)], [1, 2, 3, 4])

    def test_exact_duplicate_ids_collapse_but_replays_and_different_scores_survive(self):
        first = {**self.event(1, 'finished'), 'startTimestamp': 100, 'homeScore': {'current': 2}, 'awayScore': {'current': 1}}
        second = {**first, 'id': 2, 'homeScore': {'current': 2, 'period1': 1, 'period2': 1, 'aggregated': 5}}
        replay = {**first, 'id': 3, 'startTimestamp': 200}
        conflict = {**first, 'id': 4, 'homeScore': {'current': 3}}
        self.assertEqual([e['id'] for e in hide_superseded_events([first, second, replay, conflict])], [2, 3, 4])

    def test_event_list_rule_matches_database_rule(self):
        kept = hide_superseded_events([self.event(1, "postponed"), self.event(2, "finished")])
        self.assertEqual([e["id"] for e in kept], [2])
        self.assertEqual([e["id"] for e in hide_superseded_events([self.event(3, "postponed")])], [3])
        self.assertEqual(len(hide_superseded_events([self.event(4, "postponed", rnd=2), self.event(5, "finished", rnd=9)])), 2)
        self.assertEqual([e["id"] for e in hide_superseded_events([self.event(6, "canceled"), self.event(7, "finished")])], [7])      # cancelada = adiada


class PostponedLabelTests(TestCase):
    """Rótulo "Adiada" (H61): adiada ou cancelada, sem exceção por id, aparece como `postponed` na API; só apresentação."""

    def test_helper_follows_the_same_rule_as_hiding(self):
        from apps.catalog.visibility import is_postponed_like
        self.assertTrue(is_postponed_like("postponed", 1))
        self.assertTrue(is_postponed_like("canceled", 1))
        self.assertFalse(is_postponed_like("notstarted", 1))
        self.assertFalse(is_postponed_like("finished", 1))
        from unittest.mock import patch
        from apps.catalog import visibility
        with patch.object(visibility, "DEFINITIVE_CANCELLATION_IDS", frozenset({7})):
            self.assertFalse(is_postponed_like("canceled", 7))                   # exceção por id: não vira "Adiada"
            self.assertTrue(is_postponed_like("canceled", 8))

    def test_catalog_list_exposes_postponed(self):
        comp = c.Competition.objects.create(name="L", sofascore_id=77, format="liga")
        season = c.Season.objects.create(competition=comp, name="2026", year_start=2026, year_end=2026, sofascore_id=78)
        a, b = c.Team.objects.create(name="A", sofascore_id=1), c.Team.objects.create(name="B", sofascore_id=2)
        def mk(sid, ptype):
            return c.Match.objects.create(competition=comp, season=season, home_team=a, away_team=b, home_team_name="A", away_team_name="B", matchday=sid, date=timezone.now(),
                                          status="scheduled", sofascore_id=sid, source_coverage={"provider_status": {"type": ptype}})
        mk(1, "postponed"); mk(2, "canceled"); mk(3, "notstarted")
        rows = APIClient().get("/api/catalog/matches/").json()
        rows = rows.get("results", rows)
        self.assertEqual({r["matchday"]: r["postponed"] for r in rows}, {1: True, 2: True, 3: False})

    def test_sofascore_fixture_items_carry_the_flag(self):
        from apps.sofascore.transform import fixtures
        ev = lambda i, t: {"id": i, "homeTeam": {"id": 1, "name": "A"}, "awayTeam": {"id": 2, "name": "B"}, "status": {"type": t}, "startTimestamp": 1790000000,
                           "roundInfo": {"round": 1}, "tournament": {"uniqueTournament": {"id": 1}}, "season": {"id": 1}}
        out = {r["id"]: r for r in fixtures([ev(1, "postponed"), ev(2, "canceled"), ev(3, "notstarted"), ev(4, "finished")])}
        self.assertEqual({k: v["postponed"] for k, v in out.items()}, {"1": True, "2": True, "3": False, "4": False})
        self.assertTrue(all(v["status"] in ("scheduled", "finished") for v in out.values()))   # o status segue como antes
