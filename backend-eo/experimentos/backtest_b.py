"""
Etapa (b): backtest walk-forward da v0-CORRIGIDA com ablação (B1, B2a, B2b, B3, B4, B5 e fator de escala),
mais os baselines fortes (Poisson com médias da liga e Elo). Tudo offline, só passado.

Variantes (cada uma é uma linha na tabela de resultados):
  v0                      motor atual, sem mudança
  iso_*                   v0 + UMA correção (efeito isolado)
  c1..c6                  correções ACUMULADAS, uma adição por vez, na ordem B1, B2a, B2b, B3, B4, B5
  *_E_glob/_E_comp/_E_jogo  v0 e c6 com fator de escala do λ (ver abaixo)

Hiperparâmetros: apenas o peso da defesa (B3) e (K, mando) do Elo são escolhidos, SEMPRE ONLINE: para prever o
jogo i usa-se só a perda acumulada dos jogos com data <= data_i − 1 dia (`baselines_b.escolher_online`).
Critério de escolha do peso da defesa: log loss do PLACAR EXATO (regra de pontuação própria da distribuição
inteira de gols), no conjunto de jogos já conhecidos de todas as competições.

Fator de escala (pergunta extra do usuário): quanto do viés é só "calibração do nível de gols"?
  E_glob  λ' = S·λ com S = (gols reais + 20·2,7) / (λ total previsto + 20·2,7) somados nos jogos já conhecidos (único e global)
  E_comp  S por competição, com shrinkage para o S global (20 jogos fictícios)
  E_jogo  λ' = λ · L / (λ_casa + λ_fora), L = média de gols por jogo da competição em jogos anteriores
          (força o total ao nível da liga e só preserva a divisão entre os times; referência "estrutura sem total")
Os 20 jogos fictícios do shrinkage são um chute (não otimizado).

Rodar (de backend-eo/):  python experimentos\\backtest_b.py      (~1-3 min)
"""
from __future__ import annotations

import csv
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baselines_b as bb  # noqa: E402
import v0_offline as v0  # noqa: E402
import v0c  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS = PASTA / "dados"

#: Grade do peso da defesa (B3). None = valor do banco (5%). 25/50/75/100% são degraus escolhidos por mim (sem teste prévio).
GRADE_DEFESA = [None, 0.25, 0.5, 0.75, 1.0]
#: Pseudo-jogos do fator de escala (chute) e média de gols usada como âncora quando não há passado (2,7 = padrão do motor).
PSEUDO_ESCALA, GOLS_ANCORA = 20, 2.7
EPS = 1e-12


def variantes() -> dict:
    """nome -> (Opcoes base, usa grade de defesa?, descrição)."""
    O = v0c.Opcoes
    return {
        "v0": (O(), False, "motor atual"),
        "iso_B1": (O(b1=True), False, "só B1: xG ausente = None"),
        "iso_B2a": (O(b2a=True), False, "só B2a: eficiência neutra"),
        "iso_B2b": (O(b2b=True), False, "só B2b: forma reescalada"),
        "iso_B3": (O(), True, "só B3: defesa com peso escolhido online"),
        "iso_B4": (O(b4=True), False, "só B4: mando equilibrado"),
        "iso_B5": (O(b5=True), False, "só B5: matriz normalizada"),
        "c1_B1": (O(b1=True), False, "acumulada: B1"),
        "c2_B1_B2a": (O(b1=True, b2a=True), False, "acumulada: + B2a"),
        "c3_B1_B2a_B2b": (O(b1=True, b2a=True, b2b=True), False, "acumulada: + B2b"),
        "c4_B1_B2a_B2b_B3": (O(b1=True, b2a=True, b2b=True), True, "acumulada: + B3"),
        "c5_B1_B2a_B2b_B3_B4": (O(b1=True, b2a=True, b2b=True, b4=True), True, "acumulada: + B4"),
        "c6_B1_B2a_B2b_B3_B4_B5": (O(b1=True, b2a=True, b2b=True, b4=True, b5=True), True, "acumulada: + B5 (v0-corrigida completa)"),
    }


def perda_placar(lh, la, normalizar, hs, as_):
    m = v0c.matriz(lh, la, normalizar)
    return -np.log(np.maximum(v0c.prob_placar(m, hs, as_), EPS))


def escala(lh, la, datas, comps, hs, as_, modo, L_jogo=None):
    """Aplica o fator de escala online (só jogos já conhecidos). Devolve novos (lh, la)."""
    n = len(lh)
    out_h, out_a = lh.copy(), la.copy()
    if modo == "jogo":
        f = L_jogo / (lh + la)
        return lh * f, la * f
    A = P = 0.0
    N = 0
    por = {}
    ponteiro = 0
    limite = np.timedelta64(int(bb.ATRASO.total_seconds()), "s")
    for i in range(n):
        corte = datas[i] - limite
        while ponteiro < n and datas[ponteiro] <= corte:
            real, prev = hs[ponteiro] + as_[ponteiro], lh[ponteiro] + la[ponteiro]
            A, P, N = A + real, P + prev, N + 1
            a_c = por.setdefault(comps[ponteiro], [0.0, 0.0, 0])
            a_c[0] += real
            a_c[1] += prev
            a_c[2] += 1
            ponteiro += 1
        sg = (A + PSEUDO_ESCALA * GOLS_ANCORA) / (P + PSEUDO_ESCALA * GOLS_ANCORA)
        if modo == "global":
            s = sg
        else:
            pbar = P / N if N else GOLS_ANCORA
            ac = por.get(comps[i], [0.0, 0.0, 0])
            s = (ac[0] + PSEUDO_ESCALA * sg * pbar) / (ac[1] + PSEUDO_ESCALA * pbar)
        out_h[i], out_a[i] = lh[i] * s, la[i] * s
    return out_h, out_a


def media_total_liga(partidas: list, alvo_ids: set) -> dict:
    """L = média de gols por jogo da competição em jogos conhecidos (data <= data − 1 dia), com shrinkage a média global (10 jogos fictícios)."""
    n = len(partidas)
    datas = np.array([np.datetime64(p.date.replace(tzinfo=None)) for p in partidas])
    limite = np.timedelta64(int(bb.ATRASO.total_seconds()), "s")
    por = {}
    gl = [0, 0.0]
    ponteiro = 0
    saida = {}
    for i, p in enumerate(partidas):
        corte = datas[i] - limite
        while ponteiro < n and datas[ponteiro] <= corte:
            q = partidas[ponteiro]
            c = por.setdefault(q.competition_id, [0, 0.0])
            c[0] += 1
            c[1] += q.home_score + q.away_score
            gl[0] += 1
            gl[1] += q.home_score + q.away_score
            ponteiro += 1
        if p.id in alvo_ids:
            mg = gl[1] / gl[0] if gl[0] else GOLS_ANCORA
            c = por.get(p.competition_id, [0, 0.0])
            saida[p.id] = (c[1] + 10 * mg) / (c[0] + 10)
    return saida


def rodar() -> None:
    t0 = time.time()
    partidas = v0.carregar_partidas()
    lados, gt = v0.carregar_lados(), v0.carregar_gols_por_tempo()
    motor = v0.MotorV0Offline(partidas, lados, gt)
    xg_none = pd.read_csv(DADOS / "xg_status.csv").set_index("match_id")["xg_none"].to_dict()
    xg_ok = {k: (not v) for k, v in xg_none.items()}
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    with (DADOS / "partidas.csv").open(encoding="utf-8", newline="") as f:
        ids_times = {r["id"]: (r["home_team_id"], r["away_team_id"]) for r in csv.DictReader(f)}

    preparos, pool = {}, []
    for p in partidas:
        pr = v0c.preparar(motor, p, xg_ok)
        if pr is not None:
            preparos[p.id] = pr
            pool.append(p)
    n = len(pool)
    print(f"Pool: {n} de {len(partidas)} jogos ({100*n/len(partidas):.1f}%) [{time.time()-t0:.0f}s]")
    a_ant = pd.read_parquet(DADOS / "partidas_avaliadas.parquet")
    assert set(a_ant.match_id) == {p.id for p in pool}, "o pool da etapa b difere do pool da etapa a"

    datas = np.array([np.datetime64(p.date.replace(tzinfo=None)) for p in pool])
    comps = np.array([p.competition_id for p in pool])
    hs = np.array([p.home_score for p in pool])
    as_ = np.array([p.away_score for p in pool])
    cfg = motor.config

    # λ de cada variante
    lam, meta, escolhas = {}, {}, {}
    cache_arr = {}

    def arrays(o: v0c.Opcoes):
        chave = (o.b1, o.b2a, o.b2b, o.peso_defesa, o.b4, o.b5)
        if chave not in cache_arr:
            r = np.array([v0c.lambdas_da_variante(preparos[p.id], o, cfg) for p in pool])
            cache_arr[chave] = (r[:, 0], r[:, 1])
        return cache_arr[chave]

    for nome, (o, usa_grade, desc) in variantes().items():
        if usa_grade:
            cand = [arrays(replace(o, peso_defesa=g)) for g in GRADE_DEFESA]
            perdas = np.array([perda_placar(lh, la, o.b5, hs, as_) for lh, la in cand])
            esc = bb.escolher_online(perdas, datas, padrao=0)
            lh = np.array([cand[e][0][i] for i, e in enumerate(esc)])
            la = np.array([cand[e][1][i] for i, e in enumerate(esc)])
            escolhas[nome] = {str(g if g is not None else 'banco(0,05)'): int((esc == k).sum()) for k, g in enumerate(GRADE_DEFESA)}
            escolhas[nome + "_ultima"] = str(GRADE_DEFESA[int(esc[-1])])
        else:
            lh, la = arrays(o)
        lam[nome] = (lh, la)
        meta[nome] = {"descricao": desc, "normaliza_matriz": o.b5, "grade_defesa": usa_grade}
        print(f"  variante {nome} [{time.time()-t0:.0f}s]")

    # fator de escala sobre v0 e c6
    L_jogo_map = media_total_liga(partidas, {p.id for p in pool})
    L_jogo = np.array([L_jogo_map[p.id] for p in pool])
    for base in ("v0", "c6_B1_B2a_B2b_B3_B4_B5"):
        for modo, sufixo in (("global", "E_glob"), ("comp", "E_comp"), ("jogo", "E_jogo")):
            lh, la = lam[base]
            lam[f"{base[:2]}+{sufixo}"] = escala(lh, la, datas, comps, hs, as_, modo, L_jogo)
            meta[f"{base[:2]}+{sufixo}"] = {"descricao": f"{base} com fator de escala {sufixo}", "normaliza_matriz": meta[base]["normaliza_matriz"], "grade_defesa": False}

    # paridade com a etapa a (variante v0)
    ant = a_ant.set_index("match_id").loc[[p.id for p in pool]]
    dif = max(np.abs(ant.lambda_casa.to_numpy() - lam["v0"][0]).max(), np.abs(ant.lambda_fora.to_numpy() - lam["v0"][1]).max())
    print(f"Paridade v0 (etapa b) x v0 (etapa a): diferença máxima de λ = {dif:.2e}")
    assert dif < 1e-9

    # baselines: Poisson-liga e Elo
    pl = bb.poisson_liga(partidas, {p.id for p in pool})
    pl_h = np.array([pl[p.id][0] for p in pool])
    pl_a = np.array([pl[p.id][1] for p in pool])
    probs, _ = bb.elo_probabilidades(partidas, ids_times)
    todas_datas = np.array([np.datetime64(p.date.replace(tzinfo=None)) for p in partidas])
    y_todas = np.array([0 if p.home_score > p.away_score else 1 if p.home_score == p.away_score else 2 for p in partidas])
    valido = ~np.isnan(probs[0, :, 0])
    idx_valido = np.where(valido)[0]
    perdas_elo = np.full((len(bb.ELO_GRADE), len(partidas)), np.nan)
    for g in range(len(bb.ELO_GRADE)):
        pv = probs[g, idx_valido, :]
        perdas_elo[g, idx_valido] = -np.log(np.maximum(pv[np.arange(len(idx_valido)), y_todas[idx_valido]], EPS))
    esc_elo = bb.escolher_online(perdas_elo, todas_datas, padrao=bb.ELO_GRADE.index((20, 70)))
    elo_escolhido = np.array([probs[esc_elo[i], i] for i in range(len(partidas))])
    pos = {p.id: i for i, p in enumerate(partidas)}
    elo_pool = np.array([elo_escolhido[pos[p.id]] for p in pool])
    elo_todos = pd.DataFrame({"match_id": [partidas[i].id for i in idx_valido], "competition": [partidas[i].competition_name for i in idx_valido],
                              "tipo": [tipos.get(partidas[i].competition_name, "A_CLASSIFICAR") for i in idx_valido],
                              "y": y_todas[idx_valido], "elo_c": elo_escolhido[idx_valido, 0], "elo_e": elo_escolhido[idx_valido, 1], "elo_f": elo_escolhido[idx_valido, 2]})
    elo_todos.to_parquet(DADOS / "etapab_elo_todos.parquet", index=False)
    escolhas["elo_config_ultima"] = str(bb.ELO_GRADE[int(esc_elo[idx_valido[-1]])])
    escolhas["elo_config_contagem"] = {str(bb.ELO_GRADE[g]): int((esc_elo[idx_valido] == g).sum()) for g in range(len(bb.ELO_GRADE))}

    estavel = np.array([min(preparos[p.id].n_casa, preparos[p.id].n_fora) >= 6 for p in pool])
    df = pd.DataFrame({"match_id": [p.id for p in pool], "date": [p.date.isoformat() for p in pool], "competition_id": comps,
                       "competition": [p.competition_name for p in pool], "season": [p.season_name for p in pool],
                       "tipo": [tipos.get(p.competition_name, "A_CLASSIFICAR") for p in pool], "hs": hs, "as_": as_,
                       "estavel": estavel, "nomes_ok": [bool(p.home_name and p.away_name) for p in pool], "pl_lh": pl_h, "pl_la": pl_a,
                       "elo_c": elo_pool[:, 0], "elo_e": elo_pool[:, 1], "elo_f": elo_pool[:, 2]})
    for nome, (lh, la) in lam.items():
        df[f"lh__{nome}"], df[f"la__{nome}"] = lh, la
    df.to_parquet(DADOS / "etapab_lambdas.parquet", index=False)
    (DADOS / "etapab_meta.json").write_text(json.dumps({"variantes": meta, "escolhas": escolhas, "grade_defesa": [str(g) for g in GRADE_DEFESA],
                                                      "pool": n, "total_jogos": len(partidas)}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Concluído em {time.time()-t0:.0f}s. Escolhas online:", json.dumps(escolhas, ensure_ascii=False)[:600])


if __name__ == "__main__":
    rodar()
