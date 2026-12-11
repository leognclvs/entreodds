"""
REVERSÃO por diário (somente linhas CRIADAS, ALTERADAS ou APAGADAS pela coleta, conforme o(s) diário(s) informado(s)).

  python coleta\\reverter.py <diario.jsonl> [<outro.jsonl> ...]            -> SIMULAÇÃO (padrão): só SELECT, mostra o plano
  python coleta\\reverter.py <diario.jsonl> --aplicar                      -> aplica (SÓ COM OK EXPLÍCITO DO USUÁRIO)
Opções: --forcar  reverte também linhas que OUTRO processo alterou depois da coleta (por padrão, essas são PULADAS e listadas).

Regras:
  * linha criada pela coleta           -> apagada (na ordem inversa da criação: filhos antes dos pais);
  * linha atualizada pela coleta       -> campos voltam ao valor `antigo` da PRIMEIRA vez em que a coleta a tocou;
  * linha apagada pela coleta          -> recriada com o conteúdo `antigo`;
  * conflito: se a linha hoje difere do último valor que a coleta gravou (alguém mexeu depois), é pulada (salvo --forcar).
A simulação nunca escreve; `--aplicar` roda numa transação única (tudo ou nada).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path


def _hash(valor) -> str:
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


def ler(caminhos) -> list[dict]:
    entradas = []
    for c in caminhos:
        for linha in Path(c).read_text(encoding="utf-8").splitlines():
            if linha.strip():
                entradas.append(json.loads(linha))
    return entradas


def consolidar(entradas: list[dict]) -> dict:
    """Estado líquido por (tabela, pk): origem (criada/atualizada/apagada), antigo (1ª vez) e último 'novo'."""
    estado: dict = {}
    for e in entradas:
        op = e.get("op")
        if op not in ("create", "pk_atribuida", "update", "queryset_update", "delete"):
            continue  # cabeçalho, notas e relatórios do diário não são escritas no banco
        chave = (e["tabela"], e["pk"])
        if op == "create":
            if e["pk"] is None:
                continue  # chave automática: a próxima linha pk_atribuida identifica a linha
            estado.setdefault(chave, {"origem": "criada", "seq": e["seq"]})
        elif op == "pk_atribuida":
            estado.setdefault(chave, {"origem": "criada", "seq": e["seq"]})
        elif op in ("update", "queryset_update"):
            st = estado.setdefault(chave, {"origem": "atualizada", "seq": e["seq"], "antigo": e.get("antigo")})
            if st["origem"] == "atualizada" and st.get("antigo") is None and e.get("antigo") is not None:
                st["antigo"] = e["antigo"]
            if st["origem"] == "atualizada":
                st["ultimo_novo"] = {**st.get("ultimo_novo", {}), **e["novo"]}
        elif op == "delete":
            if chave in estado and estado[chave]["origem"] == "criada":
                estado[chave]["origem"] = "criada_e_apagada"
            else:
                estado.setdefault(chave, {"origem": "apagada", "seq": e["seq"], "antigo": e.get("antigo")})
    return estado


def _modelo(label):
    from django.apps import apps
    return apps.get_model(label)


def _converter(modelo, valores: dict) -> dict:
    campos = {f.attname: f for f in modelo._meta.concrete_fields}
    return {k: (campos[k].to_python(v) if v is not None else None) for k, v in valores.items() if k in campos}


def _conflito(modelo, pk, st) -> bool:
    """A linha hoje difere do último valor gravado pela coleta?"""
    atual = modelo._base_manager.filter(pk=pk).values().first()
    if atual is None:
        return True
    for campo, valor in (st.get("ultimo_novo") or {}).items():
        if campo.endswith("__hash"):
            if _hash(atual.get(campo[:-6])) != valor:
                return True
        elif campo.endswith("__bytes"):
            continue
        else:
            esperado = _converter(modelo, {campo: valor}).get(campo)
            if atual.get(campo) != esperado and str(atual.get(campo)) != str(valor):
                return True
    return False


def planejar(estado: dict, forcar=False) -> dict:
    plano = {"apagar": [], "restaurar": [], "recriar": [], "conflitos": [], "ausentes": []}
    for (tabela, pk), st in sorted(estado.items(), key=lambda kv: -kv[1]["seq"]):
        modelo = _modelo(tabela)
        existe = modelo._base_manager.filter(pk=pk).exists()
        if st["origem"] == "criada":
            (plano["apagar"] if existe else plano["ausentes"]).append((tabela, pk))
        elif st["origem"] == "atualizada":
            if not existe:
                plano["ausentes"].append((tabela, pk))
            elif not forcar and _conflito(modelo, pk, st):
                plano["conflitos"].append((tabela, pk))
            elif st.get("antigo"):
                plano["restaurar"].append((tabela, pk, st["antigo"]))
        elif st["origem"] == "apagada":
            if existe:
                plano["ausentes"].append((tabela, pk))
            else:
                plano["recriar"].append((tabela, pk, st["antigo"]))
    plano["recriar"].reverse()  # recria na ordem em que foi apagado
    return plano


def aplicar(plano: dict):
    from django.db import transaction
    with transaction.atomic():
        for tabela, pk in plano["apagar"]:
            _modelo(tabela)._base_manager.filter(pk=pk).delete()
        for tabela, pk, antigo in plano["restaurar"]:
            m = _modelo(tabela)
            m._base_manager.filter(pk=pk).update(**{k: v for k, v in _converter(m, antigo).items() if k != m._meta.pk.attname})
        for tabela, pk, antigo in plano["recriar"]:
            m = _modelo(tabela)
            m(**_converter(m, antigo)).save(force_insert=True)


def resumo(plano: dict) -> dict:
    return {k: dict(Counter(t[0] for t in v)) for k, v in plano.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("diarios", nargs="+")
    ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--forcar", action="store_true")
    a = ap.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    from django.db import connection
    if not a.aplicar:
        with connection.cursor() as cur:
            cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
    estado = consolidar(ler(a.diarios))
    plano = planejar(estado, a.forcar)
    print(json.dumps({"modo": "APLICAR" if a.aplicar else "SIMULAÇÃO (nada gravado)", "linhas_no_diario": len(estado), "plano": resumo(plano)}, ensure_ascii=False, indent=1))
    if a.aplicar:
        aplicar(plano)
        print("Reversão aplicada.")


if __name__ == "__main__":
    main()
