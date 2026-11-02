"""One Neon database for the web application and collection workers."""
from urllib.parse import urlsplit
import dj_database_url
from django.core.exceptions import ImproperlyConfigured


def neon_database(neon_url="", database_url="", *, testing=False):
    if testing:
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
    url = neon_url.strip() or database_url.strip()
    message = "Configure NEON_DATABASE_URL com a conexão PostgreSQL do Neon no backend e no worker."
    try:
        parts = urlsplit(url)
        hostname = parts.hostname or ""
        if parts.scheme not in {"postgres", "postgresql"} or not hostname.endswith(".neon.tech") or not parts.username or not parts.password or parts.path in {"", "/"}:
            raise ValueError
        database = dj_database_url.parse(url, conn_max_age=600, conn_health_checks=True, disable_server_side_cursors=True)
    except (ValueError, TypeError):
        raise ImproperlyConfigured(message) from None
    options = database.setdefault("OPTIONS", {})
    if options.get("sslmode") not in {"require", "verify-ca", "verify-full"}:
        options["sslmode"] = "require"
    options.setdefault("connect_timeout", 15)
    return database
