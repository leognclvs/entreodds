"""
Biblioteca da ABERTURA do conjunto lacrado: candidatos C1 e C4, regra de decisão R1 por tipo, trava e relatório.

NADA aqui abre o lacrado por conta própria: as funções recebem as partidas e o corte como argumentos. Quem decide quais dados entram é
`abrir_lacrado.py` (modo simulação = só desenvolvimento; modo real = só com flag explícita de confirmação).

Candidatos (docs/DECISOES.md, H1): C1 = v1 simples com mando por competição em copas e mistos + flags; C4 = híbrido (Elo no 1X2;
Poisson-liga nos totais e no placar). Baselines recalculados com o MESMO código e a MESMA escolha online de hiperparâmetros das etapas anteriores.
"""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import avaliar_c as ac
import avaliar_v1 as av1
import baselines_b as bb
import metricas as M
import protocolo_v1 as pr
import v1_modelo as m1

PASTA = Path(__file__).resolve().parent
ELO_PADRAO = bb.ELO_GRADE.index((20, 70))
TIPOS = ("liga", "misto", "copa")


# ───────────────────────── candidatos ─────────────────────────

def calcular_candidatos(partidas: list, corte: datetime, hp_dict: dict, ids_times: dict, xg_ok: dict, tipos: dict) -> pd.DataFrame:
    """
    Previsões walk-forward de C1 e dos baselines para as partidas com data >= corte, usando TODAS as partidas dadas (as anteriores ao
    corte para treino; as do próprio período entram em ordem de data, só depois de ocorridas). Devolve uma linha por partida avaliada.
    """
    ps = [p for p in partidas if p.home_name and p.away_name]
    d = m1.construir_dados(partidas, ids_times, xg_ok, tipos)
    assert d.ids == [p.id for p in ps]
    epoch = np.datetime64("1970-01-01T00:00:00")
    corte_d = (np.datetime64(corte.replace(tzinfo=None)) - epoch) / np.timedelta64(1, "D")
    idx = np.where(d.t >= corte_d)[0]
    if len(idx) == 0:
        raise ValueError("nenhuma partida a partir do corte")
    hp = replace(m1.HP(), **hp_dict)
    r = pr.rodar_janela_simples(d, hp, idx, descanso=False, mando_copas=True)     # C1 final: mando por competição só em copas e mistos
    # baselines com os mesmos procedimentos online
    alvo = {ps[i].id for i in idx}
    pl = bb.poisson_liga(ps, alvo)
    probs, _ = bb.elo_probabilidades(ps, ids_times)
    datas = np.array([np.datetime64(p.date.replace(tzinfo=None)) for p in ps])
    y = np.array([0 if p.home_score > p.away_score else 1 if p.home_score == p.away_score else 2 for p in ps])
    valido = ~np.isnan(probs[0, :, 0])
    iv = np.where(valido)[0]
    perdas = np.full((len(bb.ELO_GRADE), len(ps)), np.nan)
    for g in range(len(bb.ELO_GRADE)):
        pv = probs[g, iv, :]
        perdas[g, iv] = -np.log(np.maximum(pv[np.arange(len(iv)), y[iv]], 1e-12))
    esc = bb.escolher_online(perdas, datas, padrao=ELO_PADRAO)
    fl = m1.flags_confianca(r["n_casa"], r["n_fora"])
    linhas = []
    for k, i in enumerate(idx):
        p = ps[i]
        e = probs[esc[i], i] if valido[i] else np.array([np.nan] * 3)
        linhas.append({"match_id": p.id, "date": p.date.isoformat(), "competition": p.competition_name.strip(), "season": p.season_name,
                       "tipo": tipos.get(p.competition_name, "liga"), "hs": p.home_score, "as_": p.away_score,
                       "lh__C1": r["lh"][k], "la__C1": r["la"][k], "pl_lh": pl[p.id][0], "pl_la": pl[p.id][1],
                       "elo_c": e[0], "elo_e": e[1], "elo_f": e[2],
                       "n_casa": int(fl["n_jogos_casa"][k]), "n_fora": int(fl["n_jogos_fora"][k]),
                       "baixa_confianca": bool(fl["baixa_confianca"][k]), "sem_historico": bool(fl["sem_historico"][k])})
    return pd.DataFrame(linhas)


class AvalFinal(ac.AvalC):
    """Avaliação dos candidatos sobre um DataFrame de previsões (colunas de `calcular_candidatos`)."""

    def __init__(self, df: pd.DataFrame):
        df = df.copy()
        df["_t"] = pd.to_datetime(df.date, utc=True)
        df = df.sort_values(["_t", "match_id"]).reset_index(drop=True)
        self.df = df
        self.n = len(df)
        self.hs, self.as_ = df.hs.to_numpy(), df["as_"].to_numpy()
        self.y1 = np.where(self.hs > self.as_, 0, np.where(self.hs == self.as_, 1, 2))
        self.verd = {("total", L): (self.hs + self.as_ > L).astype(float) for L in av1.LINHAS_TOTAL}
        self.verd[("btts", 0.0)] = ((self.hs > 0) & (self.as_ > 0)).astype(float)
        self.pool = np.ones(self.n, bool)
        self.datas = df["_t"].dt.tz_localize(None).to_numpy().astype("datetime64[s]")
        self.cache = {}

    def modelo(self, nome: str):
        if nome == "C1":
            if nome not in self.cache:
                self.cache[nome] = self._base(self.df["lh__C1"].to_numpy(), self.df["la__C1"].to_numpy())
            return self.cache[nome]
        return super().modelo(nome)


# ───────────────────────── regra de decisão R1 (pura, testável) ─────────────────────────

def decisao_R1(a_brier: dict, a_rps: dict, b_over: dict, b_placar: dict, c_over: dict, c_btts: dict, ep_brier: float, delta_dev_brier: float, tipo: str, regras: dict) -> dict:
    """
    Aplica a regra R1 a UM tipo. Cada argumento de métrica é um dict {media, ic_baixo, ic_alto} do Δ pareado (C1 − referência).
      (a) 1X2 contra o Elo: limite superior do IC95 do Δ de Brier E de RPS < margem;
      (b) Over 2,5 e placar contra o Poisson-liga: MELHORA COM EVIDÊNCIA, isto é, IC95 do Δ inteiro abaixo de 0 (limite superior < 0)
          [emenda H9, 24/11/2026; a regra anterior aceitava 'não pior'];
      (c) ECE de Over 2,5 e de Ambos Marcam contra o Poisson-liga: Δ pontual <= 0 ou IC95 contendo 0.
    Misto e copa: se 1,96·EP observado > |Δ_dev| o tipo é INCONCLUSIVO e o padrão é o híbrido. Ligas nunca são inconclusivas.
    """
    margem_b, margem_r = regras["margem_nao_inferioridade_1x2"]["brier"], regras["margem_nao_inferioridade_1x2"]["rps"]
    ok_a = a_brier["ic_alto"] < margem_b and a_rps["ic_alto"] < margem_r
    ok_b = all(x["ic_alto"] < 0 for x in (b_over, b_placar))
    ok_c = all(x["media"] <= 0 or (x["ic_baixo"] <= 0 <= x["ic_alto"]) for x in (c_over, c_btts))
    passa = bool(ok_a and ok_b and ok_c)
    detectavel = bool(1.96 * ep_brier < abs(delta_dev_brier))
    inconclusivo = bool(tipo in regras["tipos_com_regra_de_inconclusivo"] and not detectavel)
    if inconclusivo:
        veredito = "INCONCLUSIVO -> híbrido (C4)"
    elif passa:
        veredito = "C1 adotado"
    else:
        veredito = "híbrido (C4)"
    falhas = [n for n, ok in (("(a) 1X2 não inferior ao Elo", ok_a), ("(b) Over 2,5 e placar melhores que o Poisson-liga", ok_b), ("(c) ECE não pior", ok_c)) if not ok]
    motivo = ("passa (a), (b) e (c)" if passa else "falha: " + "; ".join(falhas)) + ("; ganho de desenvolvimento NÃO detectável (inconclusivo)" if inconclusivo else "")
    return {"ok_a": bool(ok_a), "ok_b": bool(ok_b), "ok_c": bool(ok_c), "passa_R1": passa, "ganho_dev_detectavel": detectavel, "inconclusivo": inconclusivo, "veredito": veredito, "motivo": motivo}


def avaliar_tipo(A: AvalFinal, tipo: str, regras: dict) -> dict:
    mask = (A.df.tipo == tipo).to_numpy()
    n = int(mask.sum())
    if n < 20:
        return {"tipo": tipo, "n": n, "veredito": "sem jogos suficientes -> híbrido (C4)", "detalhe": None}
    im = np.where(mask)[0]
    idx = M.indices_bootstrap(n, M.rng_do_grupo(f"abertura|{tipo}"))
    P, PE, PP = A.perdas("C1"), A.perdas("elo"), A.perdas("poisson_liga")
    a_b = M.resumo_diferenca(P["brier_1x2"][im], PE["brier_1x2"][im], idx)
    a_r = M.resumo_diferenca(P["rps_1x2"][im], PE["rps_1x2"][im], idx)
    b_o = M.resumo_diferenca(P["brier_o25"][im], PP["brier_o25"][im], idx)
    b_p = M.resumo_diferenca(P["ll_placar"][im], PP["ll_placar"][im], idx)
    rng = M.rng_do_grupo(f"abertura-ece|{tipo}")
    c_o = av1.ece_dif_ic(A, "C1", "poisson_liga", mask, ("total", 2.5), rng)
    c_b = av1.ece_dif_ic(A, "C1", "poisson_liga", mask, ("btts", 0.0), rng)
    dif = P["brier_1x2"][im] - PE["brier_1x2"][im]
    ep = float(np.nanstd(dif, ddof=1) / math.sqrt(n))
    delta_dev = regras["delta_dev_c1_menos_elo"][tipo]["brier"]
    d = decisao_R1(a_b, a_r, b_o, b_p, c_o, c_b, ep, delta_dev, tipo, regras)
    return {"tipo": tipo, "n": n, "ep_brier_observado": ep, "delta_dev_brier": delta_dev, "detalhe": d, "veredito": d["veredito"],
            "a_brier": a_b, "a_rps": a_r, "b_over25": b_o, "b_placar": b_p, "c_ece_over25": c_o, "c_ece_btts": c_b}


def avaliar_tudo(df: pd.DataFrame, regras: dict) -> dict:
    A = AvalFinal(df)
    A.composto = {}
    por_tipo = {t: avaliar_tipo(A, t, regras) for t in TIPOS}
    glob = por_tipo["liga"]["veredito"]
    return {"A": A, "por_tipo": por_tipo, "veredito_global": glob, "n_total": A.n}


# ───────────────────────── relatório ─────────────────────────

def _lin(r):
    return f"{r['media']:+.4f} [{r['ic_baixo']:+.4f}; {r['ic_alto']:+.4f}]"


def relatorio_md(res: dict, regras: dict, titulo: str, extra: dict) -> str:
    A, pt = res["A"], res["por_tipo"]
    out = [f"# {titulo}\n", f"Jogos avaliados: {res['n_total']}. {extra.get('nota', '')}\n",
           "Margem de não inferioridade (a): +%.3f para Brier e RPS. Δ = C1 − referência; menor é melhor.\n" % regras["margem_nao_inferioridade_1x2"]["brier"]]
    linhas = []
    for t in TIPOS:
        r = pt[t]
        if r.get("detalhe") is None:
            linhas.append({"tipo": t, "n": r["n"], "veredito": r["veredito"]})
            continue
        d = r["detalhe"]
        linhas.append({"tipo": t, "n": r["n"], "(a) ΔBrier vs Elo": _lin(r["a_brier"]), "(a) ΔRPS vs Elo": _lin(r["a_rps"]), "(a) ok": d["ok_a"],
                       "(b) ΔOver2,5 vs PL": _lin(r["b_over25"]), "(b) ΔLogLoss placar vs PL": _lin(r["b_placar"]), "(b) ok": d["ok_b"],
                       "(c) ΔECE Over2,5": _lin(r["c_ece_over25"]), "(c) ΔECE BTTS": _lin(r["c_ece_btts"]), "(c) ok": d["ok_c"],
                       "passa R1": d["passa_R1"], "1,96·EP observado": round(1.96 * r["ep_brier_observado"], 4), "|Δ dev|": abs(r["delta_dev_brier"]),
                       "ganho dev detectável": d["ganho_dev_detectavel"], "VEREDITO": r["veredito"], "motivo": d["motivo"]})
    out.append("## 1) Três condições da R1 e veredito por tipo\n" + av1.md(pd.DataFrame(linhas)))
    out.append(f"\n## 2) VEREDITO GLOBAL (decisão das ligas): **{res['veredito_global']}**\n")
    # métricas absolutas por tipo
    ref = ["C1", "poisson_liga", "elo", "hibrido", "igual"]
    abs_ = []
    for t in TIPOS:
        mask = (A.df.tipo == t).to_numpy()
        if mask.sum() < 20:
            continue
        tab = av1.tabela_modelos(A, mask, f"abertura-abs|{t}", ref)
        tab.insert(0, "tipo", t)
        abs_.append(tab)
    todas = av1.tabela_modelos(A, np.ones(A.n, bool), "abertura-abs|todas", ref)
    todas.insert(0, "tipo", "todas")
    abs_.append(todas)
    tabela_abs = pd.concat(abs_)
    out.append("\n## 3) Métricas por tipo (C1, referências e C4 = híbrido; o C4 é o resultado SECUNDÁRIO)\n" + av1.md(tabela_abs))
    # por liga/competição
    comp = []
    for c, g in A.df.groupby("competition"):
        mask = (A.df.competition == c).to_numpy()
        n = int(mask.sum())
        if n < 10:
            comp.append({"competição": c, "tipo": g.tipo.iloc[0], "n": n, "amostra": "amostra_insuficiente (n < 10)"})
            continue
        t = av1.tabela_modelos(A, mask, f"abertura-comp|{c}", ["C1", "poisson_liga", "elo"])
        t = t[t.modelo == "C1"].iloc[0]
        comp.append({"competição": c, "tipo": g.tipo.iloc[0], "n": n, "amostra": M.classe_amostra(n), "Brier 1X2 C1": t["Brier 1X2"], "RPS 1X2 C1": t["RPS 1X2"],
                     "ΔBrier vs elo": t.get("ΔBrier 1X2 vs elo", ""), "ΔOver2,5 vs PL": t.get("ΔBrier Over2,5 vs poisson_liga", ""), "ΔLogLoss placar vs PL": t.get("ΔLogLoss placar vs poisson_liga", "")})
    tab_comp = pd.DataFrame(comp).sort_values("n", ascending=False)
    out.append("\n## 4) n e métricas por competição (por regra de amostra, quase todas são 'amostra insuficiente': leitura DESCRITIVA; o agregado decide)\n" + av1.md(tab_comp))
    fl = A.df.groupby("tipo").agg(n=("match_id", "count"), pct_baixa_confianca=("baixa_confianca", "mean"), pct_sem_historico=("sem_historico", "mean")).reset_index()
    out.append("\n## 5) Flags de confiança do C1 por tipo\n" + av1.md(fl))
    out.append("\n## 6) Observações\n- Comparações múltiplas: o C1 é o candidato primário; o C4 é resultado secundário.\n- O poder esperado (docs/DECISOES.md, H3) previa 'inconclusivo' em misto e copa.\n- Limitação: antes de 2026 só há ligas alemãs no desenvolvimento.\n")
    return "\n".join(out), tabela_abs, tab_comp


# ───────────────────────── trava ─────────────────────────

def hash_arquivos(caminhos: list) -> dict:
    return {str(Path(c).name): hashlib.sha256(Path(c).read_bytes()).hexdigest() for c in caminhos if Path(c).exists()}


def git(*args, cwd) -> str:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True).stdout.strip()


def criar_trava(caminho: Path, info: dict) -> None:
    """Cria o arquivo de trava; recusa se já existir (impede nova abertura)."""
    if caminho.exists():
        raise FileExistsError(f"O lacrado JÁ FOI ABERTO ({caminho}). Nova abertura é proibida (docs/DECISOES.md, H7).")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "x", encoding="utf-8") as f:       # modo "x": falha se existir (proteção contra corrida)
        json.dump(info, f, ensure_ascii=False, indent=1)


def agora_utc() -> str:
    return datetime.now(timezone.utc).isoformat()
