"""
Verificação SOMENTE LEITURA (sessão READ ONLY): (1) identidade do banco e comparação com o do EntreOdds, sem expor senha
nem host completo; (2) verificação de CONCORRÊNCIA (outras sessões, escritas recentes, execuções em andamento).
Uso: python coleta\\verificar_banco.py
"""
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent.parent
ENTREODDS = RAIZ.parent.parent / "2.8 EntreOdds" / "backend-eo"
sys.path.insert(0, str(RAIZ))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.db import connection  # noqa: E402


def url_do_env(arquivo: Path, chave="NEON_DATABASE_URL"):
    if not arquivo.exists():
        return None
    for linha in arquivo.read_text(encoding="utf-8", errors="replace").splitlines():
        m = re.match(rf"\s*{chave}\s*=\s*(.*)", linha)
        if m:
            return m.group(1).strip().strip("'\"")
    return None


def partes(url):
    """(endpoint sem '-pooler', banco, papel). Nada de senha nem host completo sai daqui."""
    if not url:
        return None
    u = urlparse(url)
    host = (u.hostname or "").split(".")[0].replace("-pooler", "")
    return host, (u.path or "").lstrip("/"), u.username or ""


def mascarar(endpoint):
    p = endpoint.split("-")
    return "-".join(p[:3]) + "-****" if len(p) > 3 else endpoint[:6] + "****"


print("== 1) IDENTIDADE DO BANCO")
aqui = partes(url_do_env(RAIZ / ".env"))
print("Variável usada pelo Django (config/settings.py): NEON_DATABASE_URL (tem prioridade sobre DATABASE_URL).")
print(f"Este projeto  : banco = {aqui[1]!r}, papel = {aqui[2]!r}, endpoint Neon = {mascarar(aqui[0])}")
for nome in (".env", ".env.railway-neon"):
    outro = partes(url_do_env(ENTREODDS / nome))
    if outro is None:
        print(f"EntreOdds {nome}: (sem NEON_DATABASE_URL)")
    else:
        print(f"EntreOdds {nome}: banco = {outro[1]!r}, papel = {outro[2]!r}, endpoint = {mascarar(outro[0])} -> MESMO endpoint e banco que este projeto: {outro[:2] == aqui[:2]}")
with connection.cursor() as cur:
    cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    cur.execute("select current_database(), current_user, current_setting('server_version'), current_setting('transaction_read_only')")
    print("Conexão efetiva do Django (SELECT):", cur.fetchone())

print("\n== 2) CONCORRÊNCIA (outras sessões e escritas recentes)")
agora = datetime.now(timezone.utc)
with connection.cursor() as cur:
    try:
        cur.execute("select coalesce(application_name,''), state, count(*), min(now() - query_start) "
                    "from pg_stat_activity where datname = current_database() and pid <> pg_backend_pid() group by 1, 2 order by 3 desc")
        linhas = cur.fetchall()
        print("Outras sessões neste banco (application_name, estado, n, consulta mais antiga):", linhas if linhas else "nenhuma visível")
    except Exception as exc:  # permissão limitada no Neon
        print("pg_stat_activity indisponível para este papel:", str(exc)[:100])
    for tabela, coluna in (("sofascore_apicache", "fetched_at"), ("sofascore_syncrun", "created_at"), ("catalog_match", "created_at"),
                           ("catalog_match", "finished_at")):
        try:
            cur.execute(f"select max({coluna}) from {tabela}")
            ultimo = cur.fetchone()[0]
            print(f"  última escrita em {tabela}.{coluna}: {ultimo.isoformat() if ultimo else None} ({(agora - ultimo).days} dias atrás)" if ultimo else f"  {tabela}.{coluna}: —")
        except Exception as exc:
            print(f"  {tabela}.{coluna}: erro {str(exc)[:80]}")
    cur.execute("select status, count(*) from sofascore_syncrun where status in ('pending','running') group by 1")
    print("Execuções pendentes/em andamento (SyncRun):", cur.fetchall())
    cur.execute("select cache_key, fetched_at from sofascore_apicache where kind in ('worker','block') order by fetched_at desc limit 3")
    print("Heartbeat do worker / bloqueio:", [(k, t.isoformat()) for k, t in cur.fetchall()])
    cur.execute("select count(*) from sofascore_apicache where fetched_at > now() - interval '24 hours'")
    print("ApiCache escritos nas últimas 24 h:", cur.fetchone()[0])
print("\n(Leitura dos números acima fica a cargo de quem relata: este script não emite conclusão automática.)")
