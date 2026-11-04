"""Isolated local checks; never read or write the configured production database."""
from .settings import *  # noqa: F403

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CATALOG_ALLOWED_SEASONS = None
SOFASCORE_JSON_ENABLED = False
SECURE_SSL_REDIRECT = False
PUBLIC_CACHE_SECONDS = 0
SCOPE_CACHE_SECONDS = 0
PREDICTION_CACHE_SECONDS = 0
SOFASCORE_BLOCK_CHECK_SECONDS = 0  # sem memória entre testes (o banco é revertido a cada teste)
