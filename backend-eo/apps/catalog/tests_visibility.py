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

    def test_event_list_rule_matches_database_rule(self):
        kept = hide_superseded_events([self.event(1, "postponed"), self.event(2, "finished")])
        self.assertEqual([e["id"] for e in kept], [2])
        self.assertEqual([e["id"] for e in hide_superseded_events([self.event(3, "postponed")])], [3])
        self.assertEqual(len(hide_superseded_events([self.event(4, "postponed", rnd=2), self.event(5, "finished", rnd=9)])), 2)
