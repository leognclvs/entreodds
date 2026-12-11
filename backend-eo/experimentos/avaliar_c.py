"""
Etapa (c), parte 2: ablação de Dixon-Coles, descanso e recalibração (critério R8 pré-registrado), candidatos C1..C4 e
ensaio da regra de decisão R1 EM DESENVOLVIMENTO (o ensaio NÃO decide nada: a decisão vale só no lacrado).

Lê `dados/etapac_lambdas.parquet` e as colunas de baselines de `dados/etapav1_lambdas.parquet` (ambos só desenvolvimento).
Grava `resultados/etapa_c/*.csv` e `resumo_c.md`. Rodar: python experimentos\\avaliar_c.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import avaliar_v1 as av1  # noqa: E402
import metricas as M  # noqa: E402
import recalibracao as rc  # noqa: E402
import v0c  # noqa: E402
import v1_modelo as m1  # noqa: E402

PASTA = Path(__file__).resolve().parent
DADOS, SAIDA = PASTA / "dados", PASTA / "resultados" / "etapa_c"
MERC = av1.MERC
ROT = av1.ROT
METODOS = ("platt", "beta", "iso")
MERC_RECAL = {"1x2": None, "o25": ("total", 2.5), "btts": ("btts", 0.0)}


class AvalC(av1.Avaliacao):
    def __init__(self):
        c = pd.read_parquet(DADOS / "etapac_lambdas.parquet")
        b = pd.read_parquet(DADOS / "etapav1_lambdas.parquet")[["match_id", "v0_lh", "v0_la", "cf_lh", "cf_la", "pl_lh", "pl_la", "elo_c", "elo_e", "elo_f"]]
        df = c.merge(b, on="match_id", how="left")
        df["_t"] = pd.to_datetime(df.date, utc=True)
        df = df.sort_values(["_t", "match_id"]).reset_index(drop=True)
        self.df = df
        self.n = len(df)
        self.hs, self.as_ = df.hs.to_numpy(), df["as_"].to_numpy()
        self.y1 = np.where(self.hs > self.as_, 0, np.where(self.hs == self.as_, 1, 2))
        self.verd = {("total", L): (self.hs + self.as_ > L).astype(float) for L in av1.LINHAS_TOTAL}
        self.verd[("btts", 0.0)] = ((self.hs > 0) & (self.as_ > 0)).astype(float)
        self.pool = df["v0_lh"].notna().to_numpy()
        self.datas = df["_t"].dt.tz_localize(None).to_numpy().astype("datetime64[s]")
        self.cache = {}

    def _de_matriz(self, m, ok):
        n = self.n
        p1 = np.full((n, 3), np.nan)
        pb = {k: np.full(n, np.nan) for k in MERC}
        ex = np.full(n, np.nan)
        mk = v0c.mercados(m)
        p1[ok] = mk["1x2"]
        for k in MERC:
            pb[k][ok] = mk[k]
        ex[ok] = v0c.prob_placar(m, self.hs[ok], self.as_[ok])
        return {"p1": p1, "bin": pb, "exact": ex}

    def _base(self, lh, la, rho=None):
        ok = ~np.isnan(lh)
        m = m1.distribuicao_placar(lh[ok], la[ok], None if rho is None else rho[ok])
        r = self._de_matriz(m, ok)
        r["lam"] = lh + la
        return r

    def recal_mercado(self, base: str, metodo: str, mercado: str):
        """(probabilidades recalibradas, linhas ativas) de UM mercado da variante `base`."""
        chave = ("rc", base, metodo, mercado)
        if chave not in self.cache:
            r = self.modelo(base)
            if mercado == "1x2":
                self.cache[chave] = rc.recalibrar_1x2_online(self.datas, r["p1"], self.y1, metodo)
            else:
                k = MERC_RECAL[mercado]
                self.cache[chave] = rc.aplicar_online(self.datas, r["bin"][k], self.verd[k], metodo)
        return self.cache[chave]

    def modelo(self, nome: str):
        if nome in self.cache:
            return self.cache[nome]
        d = self.df
        if "@" in nome:                      # "<base>@<metodo>" (todos os mercados) ou "<base>@<metodo>:<mercado>"
            base, resto = nome.split("@")
            metodo, _, merc = resto.partition(":")
            r0 = self.modelo(base)
            r = {"p1": r0["p1"].copy(), "bin": {k: v.copy() for k, v in r0["bin"].items()}, "exact": r0["exact"], "lam": r0["lam"]}
            for mercado in ([merc] if merc else list(MERC_RECAL)):
                p, _ = self.recal_mercado(base, metodo, mercado)
                if mercado == "1x2":
                    r["p1"] = p
                else:
                    r["bin"][MERC_RECAL[mercado]] = p
        elif nome == "v1_completa":
            r = self._base(d["lh__v1_completa"].to_numpy(), d["la__v1_completa"].to_numpy())
        elif nome == "S":
            r = self._base(d["lh__S"].to_numpy(), d["la__S"].to_numpy())
        elif nome == "S_dc":
            r = self._base(d["lh__S"].to_numpy(), d["la__S"].to_numpy(), d["rho"].to_numpy())
        elif nome == "S_desc":
            r = self._base(d["lh__S_desc"].to_numpy(), d["la__S_desc"].to_numpy())
        elif nome == "S_descC":              # diagnóstico exploratório: descanso centrado no hábito do time
            r = self._base(d["lh__S_descC"].to_numpy(), d["la__S_descC"].to_numpy())
        elif nome == "S_desc_dc":
            r = self._base(d["lh__S_desc"].to_numpy(), d["la__S_desc"].to_numpy(), d["rho_desc"].to_numpy())
        elif nome == "v0cf":
            r = self._base(d.cf_lh.to_numpy(), d.cf_la.to_numpy())
        elif nome == "poisson_liga":
            r = self._base(d.pl_lh.to_numpy(), d.pl_la.to_numpy())
        elif nome == "elo":
            r = {"p1": d[["elo_c", "elo_e", "elo_f"]].to_numpy(), "bin": None, "exact": None, "lam": None}
        elif nome == "igual":
            r = {"p1": np.full((self.n, 3), 1 / 3), "bin": {k: np.full(self.n, 0.5) for k in MERC}, "exact": np.full(self.n, 1 / 121), "lam": None}
        elif nome == "hibrido":
            pl, elo = self.modelo("poisson_liga"), self.modelo("elo")
            r = {"p1": elo["p1"], "bin": pl["bin"], "exact": pl["exact"], "lam": pl["lam"]}
        elif nome.startswith("C:"):          # candidato composto, definido em self.composto
            r = self.composto[nome]
        else:
            raise KeyError(nome)
        self.cache[nome] = r
        return r


def veredito(r):
    return "melhora" if r["ic_alto"] < 0 else "PIORA" if r["ic_baixo"] > 0 else "sem evidência"


def comparar(A, a, b, mask, grupo, controles_ece=True):
    """Δ (a − b) pareado em log loss do placar, Brier/RPS do 1X2 e ECE agregado de Over 2,5 e Ambos Marcam."""
    idx_m = np.where(mask)[0]
    idx = M.indices_bootstrap(len(idx_m), M.rng_do_grupo(f"c|{grupo}|{a}|{b}"))
    Pa, Pb = A.perdas(a), A.perdas(b)
    out = {}
    for k in ("ll_placar", "brier_1x2", "rps_1x2", "brier_o25", "brief_btts" if False else "brier_btts"):
        out[k] = M.resumo_diferenca(Pa[k][idx_m], Pb[k][idx_m], idx)
    if controles_ece:
        rng = M.rng_do_grupo(f"c-ece|{grupo}|{a}|{b}")
        out["ece_o25"] = av1.ece_dif_ic(A, a, b, mask, ("total", 2.5), rng)
        out["ece_btts"] = av1.ece_dif_ic(A, a, b, mask, ("btts", 0.0), rng)
    return out


def main():
    SAIDA.mkdir(parents=True, exist_ok=True)
    A = AvalC()
    df = A.df
    liga_pool = A.pool & (df.tipo == "liga").to_numpy()
    partes = ["# Resultados da etapa (c) em DESENVOLVIMENTO (conjunto lacrado NÃO aberto)\n",
              f"Janela de avaliação: 2025-08-01 até antes de 2026-10-05 ({A.n} jogos com nomes de time válidos; 386 jogos com nome de time vazio ficam fora do escopo). Pool das ligas: {int(liga_pool.sum())} jogos.\n",
              "Δ = A − B; menor é melhor; 'melhora' = IC95 pareado inteiro < 0; 'PIORA' = IC95 inteiro > 0.\n"]

    # ---------------- 1) R8: Dixon-Coles e descanso (contra a versão sem eles)
    r8 = []
    resultados = {}
    for nome, a, b in (("Dixon-Coles", "S_dc", "S"), ("Descanso", "S_desc", "S")):
        c = comparar(A, a, b, liga_pool, "r8liga")
        resultados[nome] = c
        controles = {k: c[k] for k in ("brier_1x2", "rps_1x2", "ece_o25", "ece_btts")}
        pior = [k for k, v in controles.items() if v["ic_baixo"] > 0]
        passa = c["ll_placar"]["ic_alto"] < 0 and not pior
        r8.append({"componente": nome, "contra": b, "ΔLogLoss placar [IC95]": av1.fmt(c["ll_placar"]), "veredito principal": veredito(c["ll_placar"]),
                   "ΔBrier 1X2": av1.fmt(c["brier_1x2"]), "ΔRPS 1X2": av1.fmt(c["rps_1x2"]), "ΔECE Over2,5": av1.fmt(c["ece_o25"]), "ΔECE BTTS": av1.fmt(c["ece_btts"]),
                   "controles com piora": ", ".join(pior) or "nenhum", "ENTRA (R8)": "SIM" if passa else "NÃO", "_passa": passa})
    dc_ok, rest_ok = r8[0]["_passa"], r8[1]["_passa"]
    base0 = "S_desc" if rest_ok else "S"
    base_dc = ("S_desc_dc" if rest_ok else "S_dc")

    # descanso e DC também em mistos/copas (informativo)
    info = []
    for nome, a, b in (("Dixon-Coles", "S_dc", "S"), ("Descanso", "S_desc", "S")):
        for tipo in ("liga", "misto", "copa", "todas"):
            mask = A.pool & ((df.tipo == tipo).to_numpy() if tipo != "todas" else True)
            if mask.sum() < 30:
                continue
            c = comparar(A, a, b, mask, f"info|{tipo}", controles_ece=False)
            info.append({"componente": nome, "grupo": f"pool: {tipo}", "n": int(mask.sum()), "ΔLogLoss placar": av1.fmt(c["ll_placar"]), "ΔBrier 1X2": av1.fmt(c["brier_1x2"]), "ΔRPS 1X2": av1.fmt(c["rps_1x2"]), "ΔBrier Over2,5": av1.fmt(c["brier_o25"])})
    r8df = pd.DataFrame(r8).drop(columns=["_passa"])
    r8df.to_csv(SAIDA / "r8_dc_descanso.csv", index=False, encoding="utf-8")
    pd.DataFrame(info).to_csv(SAIDA / "dc_descanso_por_grupo.csv", index=False, encoding="utf-8")
    rho_m = np.nanmean(df.rho)
    partes += ["\n## 1) Critério R8 (pré-registrado): Dixon-Coles e descanso, contra a versão sem eles (ligas, pool)\n" + av1.md(r8df),
               f"\nρ médio de Dixon-Coles estimado online: {rho_m:+.4f} (mín {np.nanmin(df.rho):+.3f}, máx {np.nanmax(df.rho):+.3f}). Coeficiente médio do descanso β: {np.nanmean(df.beta_desc):+.4f} (por 7 dias de diferença de descanso entre mandante e visitante, em log de gols).\n",
               "\n### Efeito por grupo (informativo, não decide)\n" + av1.md(pd.DataFrame(info))]

    # ---------------- 1b) DIAGNÓSTICO EXPLORATÓRIO do descanso (não entra em R8; serve para interpretar o resultado)
    diag = []
    for rotulo, a, b in (("descanso BRUTO vs sem descanso", "S_desc", "S"), ("descanso CENTRADO no hábito do time vs sem descanso", "S_descC", "S"), ("centrado vs bruto", "S_descC", "S_desc")):
        for tipo in ("liga", "misto"):
            mask = A.pool & (df.tipo == tipo).to_numpy()
            c = comparar(A, a, b, mask, f"diag|{tipo}", controles_ece=False)
            diag.append({"comparação": rotulo, "grupo": f"pool: {tipo}", "n": int(mask.sum()), "ΔLogLoss placar": av1.fmt(c["ll_placar"]), "ΔBrier 1X2": av1.fmt(c["brier_1x2"]), "ΔRPS 1X2": av1.fmt(c["rps_1x2"])})
    ddf = pd.DataFrame(diag)
    ddf.to_csv(SAIDA / "diagnostico_descanso.csv", index=False, encoding="utf-8")
    bet = df.groupby("bloco").agg(beta_bruto=("beta_desc", "mean"), beta_centrado=("beta_descC", "mean")).reset_index()
    # correlação do descanso bruto com a "força" do time: tendência de times com menos descanso serem mais fortes
    corr = float(np.corrcoef(df.desc.to_numpy(), (df.hs - df["as_"]).to_numpy())[0, 1])
    partes += ["\n## 1b) Diagnóstico exploratório do descanso (NÃO decide; interpreta o R8)\n" + av1.md(ddf),
               "\nCoeficiente médio β por bloco (log de gols por 7 dias de diferença de descanso):\n" + av1.md(bet),
               f"\nCorrelação entre (descanso do mandante − do visitante) e o saldo de gols observado: {corr:+.4f} (para comparação; sinal negativo = quem descansou mais fez menos saldo).\n"]

    # ---------------- 2) R8: recalibração (por mercado e método) sobre a base escolhida
    rec = []
    escolha = {}
    for mercado in MERC_RECAL:
        melhores = []
        for metodo in METODOS:
            p, ativo = A.recal_mercado(base_dc if dc_ok else base0, metodo, mercado)
            base_nome = base_dc if dc_ok else base0
            mask = liga_pool & ativo
            if mask.sum() < 200:
                rec.append({"mercado": mercado, "método": metodo, "linhas ativas (ligas)": int(mask.sum()), "veredito": "inativo/amostra pequena", "_passa": False})
                continue
            nome_rc = f"{base_nome}@{metodo}:{mercado}"
            idx_m = np.where(mask)[0]
            idx = M.indices_bootstrap(len(idx_m), M.rng_do_grupo(f"rc|{mercado}|{metodo}"))
            Pa, Pb = A.perdas(nome_rc), A.perdas(base_nome)
            chave = "brier_1x2" if mercado == "1x2" else ("brier_o25" if mercado == "o25" else "brier_btts")
            prim = M.resumo_diferenca(Pa[chave][idx_m], Pb[chave][idx_m], idx)
            controles = {}
            if mercado == "1x2":
                controles["rps_1x2"] = M.resumo_diferenca(Pa["rps_1x2"][idx_m], Pb["rps_1x2"][idx_m], idx)
            else:
                merc = ("total", 2.5) if mercado == "o25" else ("btts", 0.0)
                controles["ece"] = av1.ece_dif_ic(A, nome_rc, base_nome, mask, merc, M.rng_do_grupo(f"rcece|{mercado}|{metodo}"))
            pior = [k for k, v in controles.items() if v["ic_baixo"] > 0]
            passa = prim["ic_alto"] < 0 and not pior
            rec.append({"mercado": mercado, "método": metodo, "linhas ativas (ligas)": int(mask.sum()), "ΔBrier do mercado [IC95]": av1.fmt(prim),
                        "controle": ("ΔRPS 1X2 " + av1.fmt(controles["rps_1x2"])) if mercado == "1x2" else ("ΔECE " + av1.fmt(controles["ece"])),
                        "veredito": veredito(prim), "controles com piora": ", ".join(pior) or "nenhum", "ENTRA (R8)": "SIM" if passa else "NÃO", "_passa": passa, "_media": prim["media"]})
            if passa:
                melhores.append((prim["media"], metodo))
        if melhores:
            escolha[mercado] = min(melhores)[1]
    recdf = pd.DataFrame(rec)
    recdf.drop(columns=[c for c in recdf.columns if c.startswith("_")]).to_csv(SAIDA / "r8_recalibracao.csv", index=False, encoding="utf-8")
    partes.append(f"\n## 2) Critério R8: recalibração por mercado e método (base: {base_dc if dc_ok else base0}; ligas, só linhas com calibrador ativo)\n" +
                  av1.md(recdf.drop(columns=[c for c in recdf.columns if c.startswith('_')])) +
                  f"\nMétodo escolhido por mercado (menor Brier entre os que passaram em R8): {escolha or 'nenhum mercado passou'}.\n")

    # ---------------- 3) candidatos
    base_c3 = base_dc if dc_ok else base0
    A.composto = {}
    r_base = A.modelo(base_c3)
    r3 = {"p1": r_base["p1"].copy(), "bin": {k: v.copy() for k, v in r_base["bin"].items()}, "exact": r_base["exact"], "lam": r_base["lam"]}
    for mercado, metodo in escolha.items():
        p, _ = A.recal_mercado(base_c3, metodo, mercado)
        if mercado == "1x2":
            r3["p1"] = p
        else:
            r3["bin"][MERC_RECAL[mercado]] = p
    A.composto["C:C1"] = A.modelo(base0)
    A.composto["C:C2"] = A.modelo(base_dc if dc_ok else base0)
    A.composto["C:C3"] = r3
    A.composto["C:C4"] = A.modelo("hibrido")
    A.cache.update({k: v for k, v in A.composto.items()})
    candidatos = ["C:C1", "C:C2", "C:C3", "C:C4"]
    definicao = {"C1": f"{base0} (v1 simples{' + descanso' if rest_ok else ''} + flags)", "C2": (f"C1 + Dixon-Coles" if dc_ok else "= C1 (Dixon-Coles NÃO passou em R8)"),
                 "C3": (f"C2 + recalibração {escolha}" if escolha else "= C2 (nenhuma recalibração passou em R8)"), "C4": "híbrido: Elo (1X2) + Poisson-liga (totais, placar)"}
    # primário: o mais complexo entre C1..C3 cujos componentes adicionados passaram em R8
    primario = "C1"
    if dc_ok:
        primario = "C2"
        if escolha:
            primario = "C3"
    elif escolha:
        primario = "C3"
    partes.append("\n## 3) Candidatos (R6)\n" + av1.md(pd.DataFrame([{"candidato": k, "definição": v} for k, v in definicao.items()])) + f"\n**Candidato primário escolhido em desenvolvimento (regra R8): {primario}.**\n")

    ref_modelos = candidatos + ["v1_completa", "v0cf", "poisson_liga", "elo", "igual"]
    tabs = []
    for nome, mask in (("pool: todas", A.pool), ("pool: liga", liga_pool), ("pool: misto", A.pool & (df.tipo == "misto").to_numpy()), ("pool: copa", A.pool & (df.tipo == "copa").to_numpy()),
                       ("TODAS as partidas de desenvolvimento", np.ones(A.n, bool))):
        if mask.sum() < 30:
            continue
        t = av1.tabela_modelos(A, mask, f"c-{nome}", ref_modelos)
        t.insert(0, "grupo", nome)
        tabs.append(t)
        partes.append(f"\n### {nome} (n = {int(mask.sum())})\n" + av1.md(t.drop(columns=["grupo"])))
    pd.concat(tabs).to_csv(SAIDA / "candidatos_por_grupo.csv", index=False, encoding="utf-8")

    # ---------------- 4) simples x completa
    sc = []
    for tipo in ("liga", "misto", "copa", "todas"):
        mask = A.pool & ((df.tipo == tipo).to_numpy() if tipo != "todas" else True)
        if mask.sum() < 30:
            continue
        c = comparar(A, "S", "v1_completa", mask, f"sc|{tipo}", controles_ece=False)
        sc.append({"grupo": f"pool: {tipo}", "n": int(mask.sum()), "ΔBrier 1X2 (S − completa)": av1.fmt(c["brier_1x2"]), "ΔRPS 1X2": av1.fmt(c["rps_1x2"]), "ΔBrier Over2,5": av1.fmt(c["brier_o25"]), "ΔLogLoss placar": av1.fmt(c["ll_placar"])})
    scdf = pd.DataFrame(sc)
    scdf.to_csv(SAIDA / "simples_vs_completa.csv", index=False, encoding="utf-8")
    partes.append("\n## 4) Versão SIMPLES (R3) contra a v1 completa (Δ = simples − completa; negativo = a simples é melhor)\n" + av1.md(scdf))

    # ---------------- 5) por liga (publicáveis) e macro: candidatos contra Elo / Poisson-liga / híbrido
    pub = [c for c, g in df[liga_pool].groupby("competition") if len(g) >= M.N_PUBLICAVEL]
    linhas, L = [], []
    for comp, g in df[A.pool].groupby("competition"):
        mask = A.pool & (df.competition == comp).to_numpy()
        n = int(mask.sum())
        if n < M.N_INDICATIVO:
            continue
        t = av1.tabela_modelos(A, mask, f"c-comp|{comp}", ["C:C1", "C:C2", "C:C3", "poisson_liga", "elo", "hibrido"])
        t.insert(0, "competição", comp)
        t.insert(1, "tipo", g.tipo.iloc[0])
        t.insert(2, "amostra", M.classe_amostra(n))
        linhas.append(t)
    pd.concat(linhas).to_csv(SAIDA / "candidatos_por_competicao.csv", index=False, encoding="utf-8")
    for cand in ("C:C1", "C:C2", "C:C3"):
        for contra, ks in (("elo", ["brier_1x2", "rps_1x2"]), ("poisson_liga", ["brier_o25", "brier_btts", "ll_placar"])):
            for k in ks:
                dist, pts = [], []
                for c in pub:
                    mk = liga_pool & (df.competition == c).to_numpy()
                    a_, b_ = A.perdas(cand)[k][mk], A.perdas(contra)[k][mk]
                    idx = M.indices_bootstrap(int(mk.sum()), M.rng_do_grupo(f"macroC|{c}|{cand}|{contra}|{k}"))
                    dist.append(M.medias_bootstrap(a_ - b_, idx))
                    pts.append((a_ - b_).mean())
                dd = np.mean(dist, axis=0)
                r = {"media": float(np.mean(pts)), "ic_baixo": float(np.quantile(dd, .025)), "ic_alto": float(np.quantile(dd, .975))}
                L.append({"candidato": cand[2:], "contra": contra, "métrica": ROT[k], "ligas": len(pub), "Δ macro [IC95]": av1.fmt(r), "veredito": "empate" if r["ic_baixo"] <= 0 <= r["ic_alto"] else ("melhor" if r["ic_alto"] < 0 else "pior")})
    macro = pd.DataFrame(L)
    macro.to_csv(SAIDA / "macro_candidatos.csv", index=False, encoding="utf-8")
    partes.append(f"\n## 5) Média macro das {len(pub)} ligas publicáveis ({', '.join(pub)}): candidatos contra Elo (1X2) e Poisson-liga (totais, placar)\n" + av1.md(macro))

    # ---------------- 6) ensaio da regra R1 em desenvolvimento (NÃO decide nada)
    ensaio = []
    todas_m = np.ones(A.n, bool)
    for cand in ("C:C1", "C:C2", "C:C3"):
        idx = M.indices_bootstrap(A.n, M.rng_do_grupo(f"R1|{cand}"))
        P = A.perdas(cand)
        PE, PP = A.perdas("elo"), A.perdas("poisson_liga")
        a_b = M.resumo_diferenca(P["brier_1x2"], PE["brier_1x2"], idx)
        a_r = M.resumo_diferenca(P["rps_1x2"], PE["rps_1x2"], idx)
        b_o = M.resumo_diferenca(P["brier_o25"], PP["brier_o25"], idx)
        b_p = M.resumo_diferenca(P["ll_placar"], PP["ll_placar"], idx)
        rng = M.rng_do_grupo(f"R1ece|{cand}")
        c_o = av1.ece_dif_ic(A, cand, "poisson_liga", liga_pool, ("total", 2.5), rng)
        c_b = av1.ece_dif_ic(A, cand, "poisson_liga", liga_pool, ("btts", 0.0), rng)
        ok_a = a_b["ic_alto"] < 0.003 and a_r["ic_alto"] < 0.003
        ok_b = b_o["media"] <= 0 and b_p["media"] <= 0 and b_o["ic_baixo"] <= 0 and b_p["ic_baixo"] <= 0
        ok_c = all(x["media"] <= 0 or x["ic_baixo"] <= 0 <= x["ic_alto"] for x in (c_o, c_b))
        ensaio.append({"candidato": cand[2:], "(a) ΔBrier vs Elo": av1.fmt(a_b), "(a) ΔRPS vs Elo": av1.fmt(a_r), "(a) ok": ok_a,
                       "(b) ΔOver2,5 vs PL": av1.fmt(b_o), "(b) ΔLogLoss placar vs PL": av1.fmt(b_p), "(b) ok": ok_b,
                       "(c) ΔECE Over2,5": av1.fmt(c_o), "(c) ΔECE BTTS": av1.fmt(c_b), "(c) ok": ok_c, "passaria na R1 (ensaio)": ok_a and ok_b and ok_c})
    ens = pd.DataFrame(ensaio)
    ens.to_csv(SAIDA / "ensaio_R1_desenvolvimento.csv", index=False, encoding="utf-8")
    partes.append("\n## 6) ENSAIO da regra R1 em desenvolvimento (todas as partidas de desenvolvimento; ECE nas ligas). NÃO é a decisão: a decisão vale só no lacrado.\n" + av1.md(ens))

    # ---------------- 7) flags
    fl = m1.flags_confianca(df.n_casa.to_numpy(), df.n_fora.to_numpy())
    tabf = []
    for tipo in ("liga", "misto", "copa", "todos"):
        mk = (df.tipo == tipo).to_numpy() if tipo != "todos" else np.ones(A.n, bool)
        P, PE = A.perdas("C:C1"), A.perdas("elo")
        for nome, f in (("baixa_confianca (algum time < 4 jogos)", fl["baixa_confianca"]), ("sem_historico (algum time com 0 jogos)", fl["sem_historico"])):
            x = mk & f
            y = mk & ~f
            tabf.append({"tipo": tipo, "flag": nome, "% das partidas": round(100 * x.sum() / max(1, mk.sum()), 1), "n com flag": int(x.sum()),
                         "Brier 1X2 C1 com flag": float(P["brier_1x2"][x].mean()) if x.sum() else np.nan, "Brier 1X2 C1 sem flag": float(P["brier_1x2"][y].mean()) if y.sum() else np.nan,
                         "Brier 1X2 Elo com flag": float(PE["brier_1x2"][x].mean()) if x.sum() else np.nan})
    tf = pd.DataFrame(tabf)
    tf.to_csv(SAIDA / "flags_confianca.csv", index=False, encoding="utf-8")
    partes.append("\n## 7) Flags de confiança na previsão (R4)\n" + av1.md(tf))
    (SAIDA / "definicao_candidatos.json").write_text(json.dumps({"definicao": definicao, "primario": primario, "dc_ok": bool(dc_ok), "descanso_ok": bool(rest_ok), "recal_escolha": escolha}, ensure_ascii=False, indent=1), encoding="utf-8")
    (SAIDA / "resumo_c.md").write_text("\n".join(partes), encoding="utf-8")
    print("resumo_c.md gravado | DC entra:", dc_ok, "| descanso entra:", rest_ok, "| recal:", escolha, "| primário:", primario)


if __name__ == "__main__":
    main()
