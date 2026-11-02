from django.test import SimpleTestCase
from django.core.exceptions import ImproperlyConfigured
from .database import neon_database

NEON = "postgresql://user:secret@ep-example-pooler.sa-east-1.aws.neon.tech/neondb?sslmode=require"


class NeonDatabaseTests(SimpleTestCase):
    def test_explicit_neon_connection_wins_over_railway_database(self):
        result = neon_database(NEON, "postgresql://user:other@postgres.railway.internal/railway")
        self.assertTrue(result["HOST"].endswith(".neon.tech"))
        self.assertEqual(result["NAME"], "neondb")
        self.assertTrue(result["CONN_HEALTH_CHECKS"])
        self.assertTrue(result["DISABLE_SERVER_SIDE_CURSORS"])

    def test_legacy_neon_variable_works_without_downgrading_ssl(self):
        result = neon_database(database_url=NEON.replace("sslmode=require", "sslmode=disable"))
        self.assertEqual(result["OPTIONS"]["sslmode"], "require")

    def test_wrong_or_missing_database_is_rejected_without_exposing_credentials(self):
        for url in ("", "postgresql://user:PRIVATE@postgres.railway.internal/railway", "sqlite:///local.sqlite3", "postgresql://user:PRIVATE@neon.tech.example.com/db"):
            with self.subTest(url=url), self.assertRaises(ImproperlyConfigured) as error:
                neon_database(database_url=url)
            self.assertNotIn("PRIVATE", str(error.exception))

    def test_tests_are_isolated_from_both_remote_databases(self):
        self.assertEqual(neon_database(NEON, testing=True), {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"})
