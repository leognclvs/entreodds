"""
DIÁRIO DE ALTERAÇÕES com escrita ANTES de gravar (write-ahead) para a coleta.

Para TODA escrita que o código de coleta faz no banco, o diário recebe primeiro uma linha JSONL (com `flush` + `fsync`)
e só depois a escrita acontece. Se o processo cair no meio, o diário já contém tudo que pode ter sido tocado.

Escritas cobertas (por patch temporário, só neste processo): `Model.save_base` (save, create, update_or_create,
get_or_create), `QuerySet.bulk_create`, `QuerySet.update`, `QuerySet.delete` e `Model.delete` (inclusive os objetos em
cascata). Se uma exclusão tiver efeito não previsto (SET NULL/atualização por cascata), a operação é RECUSADA.

Linhas do diário (`op`):
  create       -> {tabela, pk, novo}                       linha nova (novo = valores; ApiCache: só hash e tamanho do payload)
  update       -> {tabela, pk, antigo, novo}               `antigo` = linha inteira ANTES, só na 1ª vez em que a linha é tocada
                                                           (nas seguintes: repetido=true e só o hash/valores novos)
  queryset_update -> {tabela, pk, antigo, novo}            igual a update, para QuerySet.update (só os campos alterados)
  delete       -> {tabela, pk, antigo}                     linha inteira antes de ser apagada
  pk_atribuida -> {tabela, pk}                             depois de criar linha com chave automática (SyncRun)
Linhas criadas neste processo e alteradas de novo depois NÃO geram novas linhas (a reversão delas é apagar).
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone

_ORIGINAIS: dict = {}
ATIVO = None   # diário instalado (para notas fora dos hooks)


def _hash(valor) -> str:
    return hashlib.sha256(json.dumps(valor, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


class Diario:
    def __init__(self, caminho, cabecalho: dict | None = None):
        self.caminho = caminho
        self.f = open(caminho, "a", encoding="utf-8")
        self.lock = threading.RLock()
        self.seq = 0
        self.criadas: set = set()
        self.antigo_registrado: set = set()
        self.escrever({"op": "cabecalho", **(cabecalho or {})})

    def escrever(self, d: dict):
        with self.lock:
            self.seq += 1
            linha = {"seq": self.seq, "t": datetime.now(timezone.utc).isoformat(), **d}
            self.f.write(json.dumps(linha, ensure_ascii=False, default=str) + "\n")
            self.f.flush()
            os.fsync(self.f.fileno())

    def fechar(self):
        with self.lock:
            self.f.close()

    # ---- serialização ----
    @staticmethod
    def valores(obj, campos=None) -> dict:
        saida = {}
        for f in obj._meta.concrete_fields:
            if campos is not None and f.name not in campos and f.attname not in campos:
                continue
            saida[f.attname] = getattr(obj, f.attname)
        return saida

    @staticmethod
    def _compacto_novo(label, vals: dict) -> dict:
        """ApiCache tem payloads enormes: no 'novo' vai só o hash e o tamanho (a reversão só precisa do 'antigo')."""
        if label.endswith("ApiCache") and "payload" in vals:
            vals = dict(vals)
            carga = vals.pop("payload")
            vals["payload__hash"] = _hash(carga)
            vals["payload__bytes"] = len(json.dumps(carga, default=str))
        return vals

    # ---- registros (sempre ANTES da escrita) ----
    def antes_de_salvar(self, obj, update_fields=None):
        label, pk = obj._meta.label, obj.pk
        chave = (label, str(pk)) if pk is not None else None
        if chave in self.criadas:
            return None
        existente = None
        if pk is not None:
            existente = type(obj)._base_manager.filter(pk=pk).values().first()
        campos = set(update_fields) if update_fields else None
        novo = self._compacto_novo(label, self.valores(obj, campos))
        if existente is None:
            self.escrever({"op": "create", "tabela": label, "pk": None if pk is None else str(pk), "novo": novo})
            if chave:
                self.criadas.add(chave)
            return "create"
        entrada = {"op": "update", "tabela": label, "pk": str(pk), "novo": novo}
        if chave not in self.antigo_registrado:
            entrada["antigo"] = existente if campos is None else {k: v for k, v in existente.items() if k in campos or k == obj._meta.pk.attname}
            self.antigo_registrado.add(chave)
        else:
            entrada["repetido"] = True
        self.escrever(entrada)
        return "update"

    def registrar_criacao_em_lote(self, obj, ignore_conflicts=False):
        if obj.pk is None:
            raise RuntimeError(f"bulk_create de {obj._meta.label} sem chave definida no cliente: o diário não consegue registrar. Operação recusada.")
        self.escrever({"op": "create", "tabela": obj._meta.label, "pk": str(obj.pk), "em_lote": True,
                       "ignore_conflicts": ignore_conflicts, "novo": self._compacto_novo(obj._meta.label, self.valores(obj))})
        self.criadas.add((obj._meta.label, str(obj.pk)))

    def registrar_exclusao(self, obj):
        chave = (obj._meta.label, str(obj.pk))
        if chave in self.criadas:
            self.escrever({"op": "delete", "tabela": chave[0], "pk": chave[1], "criada_neste_processo": True})
            return
        antigo = type(obj)._base_manager.filter(pk=obj.pk).values().first() or self.valores(obj)
        self.escrever({"op": "delete", "tabela": chave[0], "pk": chave[1], "antigo": antigo})


def _enumerar_exclusao(diario: Diario, instancias_ou_qs, using, keep_parents=False):
    from django.db.models.deletion import Collector
    col = Collector(using=using or "default")
    col.collect(instancias_ou_qs, keep_parents=keep_parents)
    def _tem_linhas(x):
        return x.exists() if hasattr(x, "exists") else bool(x)
    if any(_tem_linhas(x) for lista in col.field_updates.values() for x in (lista if isinstance(lista, (list, tuple, set)) else [lista])):
        raise RuntimeError("Exclusão com SET NULL/atualização em cascata: efeito não previsto pelo diário. Operação RECUSADA.")
    vistos = set()
    for _modelo, objs in col.data.items():
        for o in objs:
            if (o._meta.label, str(o.pk)) not in vistos:
                vistos.add((o._meta.label, str(o.pk)))
                diario.registrar_exclusao(o)
    for qs in col.fast_deletes:
        for o in qs:
            if (o._meta.label, str(o.pk)) not in vistos:
                vistos.add((o._meta.label, str(o.pk)))
                diario.registrar_exclusao(o)


def instalar(diario: Diario):
    """Aplica os patches. Chame `desinstalar()` ao terminar (os testes precisam)."""
    from django.db import models
    from django.db.models.query import QuerySet
    global ATIVO
    if _ORIGINAIS:
        raise RuntimeError("Diário já instalado neste processo.")
    ATIVO = diario
    _ORIGINAIS.update({
        "save_base": models.Model.save_base, "bulk_create": QuerySet.bulk_create, "update": QuerySet.update,
        "qs_delete": QuerySet.delete, "m_delete": models.Model.delete,
    })
    o = _ORIGINAIS

    def save_base(self, raw=False, force_insert=False, force_update=False, using=None, update_fields=None):
        tinha_pk = self.pk is not None
        diario.antes_de_salvar(self, update_fields)
        r = o["save_base"](self, raw=raw, force_insert=force_insert, force_update=force_update, using=using, update_fields=update_fields)
        if not tinha_pk and self.pk is not None:
            diario.escrever({"op": "pk_atribuida", "tabela": self._meta.label, "pk": str(self.pk)})
            diario.criadas.add((self._meta.label, str(self.pk)))
        return r

    def bulk_create(self, objs, *a, **kw):
        objs = list(objs)
        for ob in objs:
            diario.registrar_criacao_em_lote(ob, kw.get("ignore_conflicts", False))
        return o["bulk_create"](self, objs, *a, **kw)

    def update(self, **kw):
        label = self.model._meta.label
        campos = list(kw)
        for linha in self.values("pk", *campos):
            chave = (label, str(linha["pk"]))
            if chave in diario.criadas:
                continue
            entrada = {"op": "queryset_update", "tabela": label, "pk": str(linha["pk"]), "novo": {k: str(v) for k, v in kw.items()}}
            if chave not in diario.antigo_registrado:
                entrada["antigo"] = {k: linha[k] for k in campos}
                diario.antigo_registrado.add(chave)
            else:
                entrada["repetido"] = True
            diario.escrever(entrada)
        return o["update"](self, **kw)

    def qs_delete(self):
        _enumerar_exclusao(diario, self._chain(), self.db)
        return o["qs_delete"](self)

    def m_delete(self, using=None, keep_parents=False):
        _enumerar_exclusao(diario, [self], using or self._state.db, keep_parents)
        return o["m_delete"](self, using=using, keep_parents=keep_parents)

    models.Model.save_base, QuerySet.bulk_create, QuerySet.update = save_base, bulk_create, update
    QuerySet.delete, models.Model.delete = qs_delete, m_delete


def desinstalar():
    from django.db import models
    from django.db.models.query import QuerySet
    global ATIVO
    ATIVO = None
    if not _ORIGINAIS:
        return
    models.Model.save_base, QuerySet.bulk_create, QuerySet.update = _ORIGINAIS["save_base"], _ORIGINAIS["bulk_create"], _ORIGINAIS["update"]
    QuerySet.delete, models.Model.delete = _ORIGINAIS["qs_delete"], _ORIGINAIS["m_delete"]
    _ORIGINAIS.clear()
