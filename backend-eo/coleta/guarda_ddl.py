"""
GUARDA CONTRA DDL: o papel do banco é proprietário (permissões totais), mas a coleta só pode fazer DML.
`instalar()` intercepta TODA instrução SQL enviada por qualquer conexão do processo (inclusive threads) e levanta
`ComandoNaoPermitido` ANTES de enviá-la ao banco se não for SELECT/INSERT/UPDATE/DELETE/WITH, controle de transação
(BEGIN/COMMIT/ROLLBACK/SAVEPOINT/RELEASE) ou os SET/SHOW inofensivos que o Django emite (fuso, sessão, restrições).
CREATE/ALTER/DROP/TRUNCATE/GRANT/REVOKE/COPY/VACUUM/etc. nunca passam.
"""
import re

from django.db.backends import utils

_PERMITIDOS = ("select", "insert", "update", "delete", "with", "begin", "commit", "rollback", "savepoint", "release", "show",
               "start transaction", "end")
_SET_PERMITIDOS = ("set time zone", "set constraints", "set session characteristics", "set transaction", "set statement_timeout", "set default_transaction")
_ORIGINAL = {}


class ComandoNaoPermitido(RuntimeError):
    pass


def verificar(sql) -> None:
    texto = sql.decode("utf-8", "ignore") if isinstance(sql, bytes) else str(sql)
    inicio = re.sub(r"^[\s(]+", "", re.sub(r"/\*.*?\*/", " ", texto, flags=re.S)).lower()
    if inicio.startswith("set "):
        if not inicio.startswith(_SET_PERMITIDOS):
            raise ComandoNaoPermitido(f"SET não previsto bloqueado: {texto[:80]!r}")
        return
    if not inicio.startswith(_PERMITIDOS):
        raise ComandoNaoPermitido(f"Comando fora de DML bloqueado antes de chegar ao banco: {texto[:80]!r}")
    if inicio.startswith("with") and re.search(r"\b(create|alter|drop|truncate|grant|revoke)\b", inicio):
        raise ComandoNaoPermitido(f"WITH suspeito bloqueado: {texto[:80]!r}")


def instalar() -> None:
    if _ORIGINAL:
        return
    original = utils.CursorWrapper._execute_with_wrappers
    _ORIGINAL["f"] = original

    def guardada(self, sql, params, many, executor):
        verificar(sql)
        return original(self, sql, params, many, executor)

    utils.CursorWrapper._execute_with_wrappers = guardada


def desinstalar() -> None:
    if _ORIGINAL:
        utils.CursorWrapper._execute_with_wrappers = _ORIGINAL.pop("f")
