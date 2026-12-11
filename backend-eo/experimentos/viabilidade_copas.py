"""
Viabilidade de compartilhar o rating de um time entre competições (item 7 do usuário). SÓ MEDE, não implementa.

Para cada jogo de copa/misto (nomes de time não vazios), conta quantos jogos ANTERIORES (até 365 dias antes, nunca
posteriores) cada time tem: (a) na própria competição+temporada (regra do v0: >= 2), (b) em competições de LIGA do
banco, (c) em qualquer competição. Time = id do time; sem id, o nome. Mostra a % de jogos em que os dois times têm
>= N jogos de histórico em outras competições. Rodar: python experimentos/viabilidade_copas.py
"""
from __future__ import annotations
from collections import defaultdict
from pathlib import Path
import bisect
import pandas as pd

PASTA = Path(__file__).resolve().parent
N_MIN = 8   # nº mínimo de jogos para estimar um rating minimamente estável (chute; a v1 testará 2/4/6/8)
JANELA_DIAS = 365


def main() -> None:
    p = pd.read_csv(PASTA / "dados" / "partidas.csv", keep_default_na=False)
    p = p[(p.home_team_name != "") & (p.away_team_name != "")].copy()
    tipos = pd.read_csv(PASTA / "tipos_competicao.csv").set_index("competition")["tipo"].to_dict()
    p["tipo"] = p.competition_name.map(tipos)
    p["t"] = pd.to_datetime(p["date"], utc=True)
    p = p.sort_values(["t", "id"]).reset_index(drop=True)
    ch = lambda i, n: i if i else f"nome:{n}"
    p["kh"] = [ch(i, n) for i, n in zip(p.home_team_id, p.home_team_name)]
    p["ka"] = [ch(i, n) for i, n in zip(p.away_team_id, p.away_team_name)]
    hist = defaultdict(list)       # time -> [(t, tipo, comp_season)]
    for r in p.itertuples():
        for k in (r.kh, r.ka):
            hist[k].append((r.t, r.tipo, (r.competition_id, r.season_id)))
    tempos = {k: [x[0] for x in v] for k, v in hist.items()}
    def conta(k, t, cs):
        i = bisect.bisect_left(tempos[k], t)           # jogos estritamente anteriores
        j = bisect.bisect_left(tempos[k], t - pd.Timedelta(days=JANELA_DIAS))
        janela = hist[k][j:i]
        return (sum(1 for x in janela if x[2] == cs), sum(1 for x in janela if x[1] == "liga" and x[2] != cs), len(janela))
    linhas = []
    alvo = p[p.tipo.isin(["copa", "misto"])]
    for r in alvo.itertuples():
        cs = (r.competition_id, r.season_id)
        h, a = conta(r.kh, r.t, cs), conta(r.ka, r.t, cs)
        linhas.append({"competition": r.competition_name, "tipo": r.tipo, "v0_ok": min(h[0], a[0]) >= 2,
                       "liga_ok": min(h[1], a[1]) >= N_MIN, "qualquer_ok": min(h[2], a[2]) >= N_MIN,
                       "um_time_sem_nenhum": min(h[2], a[2]) == 0})
    d = pd.DataFrame(linhas)
    g = d.groupby(["tipo", "competition"]).agg(jogos=("v0_ok", "size"), v0_ok=("v0_ok", "mean"), liga_ok=("liga_ok", "mean"), qualquer_ok=("qualquer_ok", "mean"),
                                               sem_historico=("um_time_sem_nenhum", "mean")).reset_index()
    tot = d.groupby("tipo").agg(jogos=("v0_ok", "size"), v0_ok=("v0_ok", "mean"), liga_ok=("liga_ok", "mean"), qualquer_ok=("qualquer_ok", "mean"), sem_historico=("um_time_sem_nenhum", "mean")).reset_index()
    for df in (g, tot):
        for c in ("v0_ok", "liga_ok", "qualquer_ok", "sem_historico"):
            df[c] = (100 * df[c]).round(1)
    tot["competition"] = "(todas)"
    out = pd.concat([tot, g]).rename(columns={"v0_ok": "% com >=2 jogos na própria competição (regra v0)", "liga_ok": f"% com >={N_MIN} jogos em LIGAS do banco (365d)",
                                              "qualquer_ok": f"% com >={N_MIN} jogos em qualquer competição (365d)", "sem_historico": "% com algum time sem NENHUM jogo no banco"})
    out.to_csv(PASTA / "resultados" / "etapa_b" / "viabilidade_rating_compartilhado.csv", index=False, encoding="utf-8")
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
