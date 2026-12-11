"""
Etapa (d) — dados de escanteios e cartões (SOMENTE LEITURA do arquivo local `dados/partidas.csv`).

Regras (pedidas pelo usuário e registradas em docs/DECISOES.md, H11):
  1. Fora do desenvolvimento qualquer jogo com data >= 2026-12-01 00:00 UTC (corte do futuro lacrado-D; hoje nenhum existe).
  2. Jogos com nome de time vazio (ou times iguais) ficam fora (mesma regra das etapas anteriores).
  3. "Sem dado" (nunca vira zero de verdade):
       * ESCANTEIOS: 0 nos dois lados => sem dado. (Escanteio 0×0 num jogo completo é praticamente impossível;
         dos 870 casos, 854 não têm nenhuma outra estatística e 16 têm: tratados como sem dado, e contados.)
       * AMARELOS: 0 nos dois lados SÓ é "sem dado" se o jogo não tem NENHUMA outra estatística preenchida
         (finalizações, no alvo, faltas, passes, posse) — mesma lógica do xG. Com outras estatísticas preenchidas,
         o zero é tratado como real (jogo sem amarelos existe).
  4. Cobertura: por competição-temporada e por mercado, se menos de 90% dos jogos têm dado, a competição-temporada
     INTEIRA fica fora desse mercado (treino e teste), com contagem informada.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

PASTA = Path(__file__).resolve().parent
PASTA_DADOS = PASTA / "dados"

#: Corte do futuro lacrado-D (DECISOES.md H5): nada com data >= isto entra no desenvolvimento.
CORTE_LACRADO_D = datetime(2026, 12, 1, tzinfo=timezone.utc)
#: Cobertura mínima por competição-temporada e mercado (mesmo gate de ≥ 90% usado antes).
COBERTURA_MINIMA = 0.90
OUTRAS_ESTATISTICAS = ("shots", "shots_on_target", "fouls", "passes", "possession")


@dataclass
class JogoD:
    id: str
    data: datetime
    comp_id: str
    comp: str
    temporada: str
    mandante: str   # id do time
    visitante: str
    arbitro: str    # "" quando desconhecido
    esc_c: float
    esc_f: float
    am_c: float
    am_f: float
    outras_preenchidas: bool
    nome_c: str = ""
    nome_f: str = ""


def _num(v: str) -> float:
    try:
        return float(v) if v not in ("", None) else 0.0
    except ValueError:
        return 0.0


def ler_jogos(pasta: Path = PASTA_DADOS) -> tuple[list[JogoD], dict]:
    """Lê o CSV, aplica as regras 1 e 2 e devolve (jogos ordenados por data/id, contagens das exclusões)."""
    jogos: list[JogoD] = []
    contagem = {"total_no_arquivo": 0, "excluidos_data_lacrado_d": 0, "excluidos_nome_vazio_ou_igual": 0}
    with (pasta / "partidas.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            contagem["total_no_arquivo"] += 1
            data = datetime.fromisoformat(r["date"])
            if data >= CORTE_LACRADO_D:
                contagem["excluidos_data_lacrado_d"] += 1
                continue
            nc, nf = (r["home_team_name"] or "").strip(), (r["away_team_name"] or "").strip()
            if not nc or not nf or nc == nf:
                contagem["excluidos_nome_vazio_ou_igual"] += 1
                continue
            outras = any(_num(r[f"home_{c}"]) != 0 or _num(r[f"away_{c}"]) != 0 for c in OUTRAS_ESTATISTICAS)
            jogos.append(JogoD(
                id=r["id"], data=data, comp_id=r["competition_id"], comp=r["competition_name"],
                temporada=r["season_name"], mandante=r["home_team_id"], visitante=r["away_team_id"],
                arbitro=(r["referee_name"] or "").strip(),
                esc_c=_num(r["home_corners"]), esc_f=_num(r["away_corners"]),
                am_c=_num(r["home_yellow_cards"]), am_f=_num(r["away_yellow_cards"]),
                outras_preenchidas=outras, nome_c=nc, nome_f=nf,
            ))
    jogos.sort(key=lambda j: (j.data, j.id))
    return jogos, contagem


def tem_dado(j: JogoD, mercado: str) -> bool:
    """Regra 3. `mercado` ∈ {"escanteios", "cartoes"}."""
    if mercado == "escanteios":
        return not (j.esc_c == 0 and j.esc_f == 0)
    if mercado == "cartoes":
        return not (j.am_c == 0 and j.am_f == 0 and not j.outras_preenchidas)
    raise ValueError(mercado)


def contagens_sem_dado(jogos: list[JogoD]) -> dict:
    """Quantos jogos a regra 3 afeta (para o relatório)."""
    esc00 = [j for j in jogos if j.esc_c == 0 and j.esc_f == 0]
    am00 = [j for j in jogos if j.am_c == 0 and j.am_f == 0]
    return {
        "jogos_validos": len(jogos),
        "escanteios_zero_zero": len(esc00),
        "escanteios_zero_zero_sem_outras_estatisticas": sum(1 for j in esc00 if not j.outras_preenchidas),
        "escanteios_zero_zero_com_outras_estatisticas": sum(1 for j in esc00 if j.outras_preenchidas),
        "amarelos_zero_zero": len(am00),
        "amarelos_zero_zero_sem_outras_estatisticas_(sem_dado)": sum(1 for j in am00 if not j.outras_preenchidas),
        "amarelos_zero_zero_com_outras_estatisticas_(zero_real)": sum(1 for j in am00 if j.outras_preenchidas),
    }


def cobertura_por_competicao_temporada(jogos: list[JogoD], mercado: str) -> list[dict]:
    """Linhas {competicao, temporada, n, n_com_dado, cobertura, passa} (gate de ≥ 90%)."""
    grupos: dict[tuple[str, str, str], list[JogoD]] = {}
    for j in jogos:
        grupos.setdefault((j.comp_id, j.comp, j.temporada), []).append(j)
    linhas = []
    for (cid, comp, temp), js in sorted(grupos.items(), key=lambda kv: (kv[0][1], kv[0][2])):
        n_ok = sum(1 for j in js if tem_dado(j, mercado))
        cob = n_ok / len(js)
        linhas.append({"comp_id": cid, "competicao": comp, "temporada": temp, "n": len(js), "n_com_dado": n_ok,
                       "cobertura": round(cob, 4), "passa": cob >= COBERTURA_MINIMA})
    return linhas


def jogos_elegiveis(jogos: list[JogoD], mercado: str, forcar_grupos: set | None = None) -> tuple[list[JogoD], dict]:
    """Aplica gate de cobertura e regra 3; devolve (jogos elegíveis, contagens de exclusão por motivo).
    `forcar_grupos` {(nome da competição, temporada)} ignora o gate SÓ nesses grupos (análise de sensibilidade, reportada à parte)."""
    cob = cobertura_por_competicao_temporada(jogos, mercado)
    ok_grupo = {(l["comp_id"], l["temporada"]) for l in cob if l["passa"] or (l["competicao"], l["temporada"]) in (forcar_grupos or set())}
    out, c = [], {"entrada": len(jogos), "fora_por_cobertura_da_competicao_temporada": 0, "fora_por_sem_dado": 0}
    for j in jogos:
        if (j.comp_id, j.temporada) not in ok_grupo:
            c["fora_por_cobertura_da_competicao_temporada"] += 1
        elif not tem_dado(j, mercado):
            c["fora_por_sem_dado"] += 1
        else:
            out.append(j)
    c["elegiveis"] = len(out)
    c["competicoes_temporadas_fora"] = [f'{l["competicao"]} {l["temporada"]} (n={l["n"]}, cobertura {l["cobertura"]:.0%})'
                                         for l in cob if not l["passa"]]
    return out, c


def tipos_competicao(pasta: Path = PASTA) -> dict[str, str]:
    with (pasta / "tipos_competicao.csv").open(encoding="utf-8", newline="") as f:
        return {r["competition"]: r["tipo"] for r in csv.DictReader(f)}
