"""
Backtest WALK-FORWARD do motor v0 (o motor atual, sem mudanças) + baselines. Roda 100% offline.

Para cada partida encerrada M (data D), em ordem cronológica:
  * v0: previsão feita só com jogos da MESMA competição e temporada anteriores a D (ver v0_offline.py);
  * baseline "igual": 1/3 em cada resultado do 1X2, 0,5 nos mercados binários, 1/121 no placar exato;
  * baseline "frequência da liga": frequência histórica do mercado na MESMA competição, usando apenas
    partidas com data ESTRITAMENTE anterior a D (inclui temporadas anteriores da competição), suavizada
    com a regra de Laplace  p = (k + 1) / (n + m)  (m = nº de resultados possíveis; 3 no 1X2, 2 nos
    binários, 121 no placar exato). Sem nenhum jogo anterior, vira exatamente o baseline "igual".

Nada é ajustado olhando o futuro: o v0 usa os pesos FIXOS que já estão no banco (não há otimização
nesta etapa), logo não há risco de sobreajuste. Os baselines só usam contagens do passado.

Limitação conhecida (vale para v0 e baselines, igual ao serviço real): o corte é `data < D`; um jogo
da mesma liga que começou menos de ~2 h antes ainda pode estar em andamento no horário de D. O efeito
é mínimo (a previsão de M não usa o jogo do próprio time, que não joga duas vezes), mas fica registrado.

Saídas em `dados/` (regeneráveis, não versionadas): previsoes_1x2.parquet, previsoes_binarios.parquet,
previsoes_placar.parquet, partidas_avaliadas.parquet, qualidade_competicao_temporada.csv.

Rodar (de `backend-eo/`, com o Python do sistema; precisa de numpy, pandas e pyarrow):
    python experimentos\\backtest_v0.py
"""
from __future__ import annotations

import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v0_offline as v0  # noqa: E402

PASTA_DADOS = v0.PASTA_DADOS

#: Linhas avaliadas por mercado (prioridade do usuário: 1X2, Over/Under 0,5 a 3,5, BTTS, gols por time,
#: placar exato, escanteios e cartões). Linhas de escanteios/cartões são as centrais do motor.
LINHAS_TOTAL = [0.5, 1.5, 2.5, 3.5]
LINHAS_TIME = [0.5, 1.5, 2.5]
LINHAS_ESCANTEIOS = [8.5, 9.5, 10.5]
LINHAS_CARTOES = [2.5, 3.5, 4.5]  # cartões AMARELOS (é o que o motor modela; vermelhos não entram)

#: Nº de células do placar exato (0..10 gols para cada lado), usado no baseline "igual" e no Laplace.
N_PLACARES = 121

#: Cobertura mínima de escanteios/cartões (partidas com total > 0) para uma competição+temporada ser
#: considerada com "estatística útil" e entrar na avaliação desses mercados. 0,90 é uma escolha desta
#: etapa (as ligas boas ficam em 97-100%; as ruins, abaixo de 50%); a separação é grande, então o corte é robusto.
COBERTURA_MINIMA = 0.90

#: Mínimo de jogos anteriores de cada time para entrar no subconjunto "estável" (corte secundário).
MINIMO_ESTAVEL = 6


def classificar_xg(p: v0.Partida) -> str:
    """
    Regra do usuário para xG (etapa a só CLASSIFICA, não altera o v0):
      * 'sem_dado_certo'  : xG 0 nos dois lados E finalizações 0 nos dois lados;
      * 'sem_dado_AVISAR' : xG 0 nos dois lados MAS há finalizações (o usuário quer ser avisado);
      * 'xg_um_lado_zero' : só um dos lados com xG 0 (pode ser xG baixo de verdade);
      * 'com_xg'          : os dois lados com xG > 0.
    """
    if p.hxg == 0 and p.axg == 0:
        return "sem_dado_certo" if (p.hshots == 0 and p.ashots == 0) else "sem_dado_AVISAR"
    if p.hxg == 0 or p.axg == 0:
        return "xg_um_lado_zero"
    return "com_xg"


def qualidade_por_competicao_temporada(partidas: list[v0.Partida]) -> pd.DataFrame:
    """Cobertura REAL (não-zero) por competição e temporada, e os 'portões' de dados úteis."""
    linhas = defaultdict(lambda: Counter())
    info = {}
    for p in partidas:
        k = (p.competition_id, p.season_id)
        c = linhas[k]
        c["n"] += 1
        c["escanteios"] += (p.hcorners + p.acorners) > 0
        c["amarelos"] += (p.hyellow + p.ayellow) > 0
        c["finalizacoes"] += (p.hshots + p.ashots) > 0
        c["xg_com_dado"] += (p.hxg > 0 or p.axg > 0)
        c[classificar_xg(p)] += 1
        c["arbitro"] += bool(p.referee)
        info[k] = (p.competition_name, p.season_name, p.format)
    registros = []
    for k, c in linhas.items():
        n = c["n"]
        nome, temp, formato = info[k]
        registros.append({
            "competition_id": k[0], "competition": nome, "season_id": k[1], "season": temp, "format": formato, "n_jogos": n,
            "pct_escanteios": c["escanteios"] / n, "pct_amarelos": c["amarelos"] / n, "pct_finalizacoes": c["finalizacoes"] / n,
            "pct_xg": c["xg_com_dado"] / n, "pct_arbitro": c["arbitro"] / n,
            "xg_sem_dado_certo": c["sem_dado_certo"], "xg_sem_dado_AVISAR": c["sem_dado_AVISAR"],
            "xg_um_lado_zero": c["xg_um_lado_zero"], "xg_com_dado": c["com_xg"],
            "portao_escanteios": c["escanteios"] / n >= COBERTURA_MINIMA,
            "portao_cartoes": c["amarelos"] / n >= COBERTURA_MINIMA,
        })
    return pd.DataFrame(registros).sort_values(["competition", "season"]).reset_index(drop=True)


class FrequenciaLiga:
    """Contadores históricos por competição, atualizados só DEPOIS de prever todos os jogos de um mesmo instante."""

    def __init__(self):
        self.c1x2 = defaultdict(lambda: [0, 0, 0])
        self.cbin = defaultdict(lambda: [0, 0])  # (comp, chave) -> [sucessos, n]
        self.cplacar = defaultdict(Counter)
        self.nplacar = defaultdict(int)

    def p_1x2(self, comp: str) -> tuple[float, float, float]:
        k = self.c1x2[comp]
        n = sum(k)
        return tuple((x + 1) / (n + 3) for x in k)

    def p_bin(self, comp: str, chave: tuple) -> float:
        k, n = self.cbin[(comp, chave)]
        return (k + 1) / (n + 2)

    def p_placar(self, comp: str, h: int, a: int) -> float:
        return (self.cplacar[comp][(min(h, 11), min(a, 11))] + 1) / (self.nplacar[comp] + N_PLACARES)

    def atualizar(self, comp: str, y1x2: int, binarios: dict, h: int, a: int) -> None:
        self.c1x2[comp][y1x2] += 1
        for chave, y in binarios.items():
            self.cbin[(comp, chave)][0] += int(y)
            self.cbin[(comp, chave)][1] += 1
        self.cplacar[comp][(min(h, 11), min(a, 11))] += 1
        self.nplacar[comp] += 1


def resultados_reais(p: v0.Partida, portao_esc: bool, portao_car: bool) -> tuple[int, dict]:
    """Desfecho 1X2 (0 casa, 1 empate, 2 fora) e dicionário {chave do mercado binário: 0/1} do jogo."""
    h, a = p.home_score, p.away_score
    y1x2 = 0 if h > a else 1 if h == a else 2
    bins = {}
    for L in LINHAS_TOTAL:
        bins[("total", L)] = h + a > L
    bins[("btts", 0.0)] = h > 0 and a > 0
    for L in LINHAS_TIME:
        bins[("casa", L)] = h > L
        bins[("fora", L)] = a > L
    if portao_esc:
        for L in LINHAS_ESCANTEIOS:
            bins[("escanteios", L)] = p.hcorners + p.acorners > L
    if portao_car:
        for L in LINHAS_CARTOES:
            bins[("cartoes", L)] = p.hyellow + p.ayellow > L
    return y1x2, bins


def probabilidades_v0(res: v0.ResultadoV0, portao_esc: bool, portao_car: bool) -> tuple[list[float], dict]:
    """Probabilidades do motor v0 para os mesmos mercados (1X2 e dicionário de binários)."""
    um_x_dois = [o.probability for o in res.markets["1x2"].outcomes]  # casa, empate, fora
    m = res.matrix
    bins = {}
    for L in LINHAS_TOTAL:
        bins[("total", L)] = v0.p_over_total(m, L)
    bins[("btts", 0.0)] = res.markets["btts"].outcomes[0].probability  # "Sim"
    for L in LINHAS_TIME:
        bins[("casa", L)] = v0.p_over_time(m, "home", L)
        bins[("fora", L)] = v0.p_over_time(m, "away", L)
    if portao_esc:
        por_rotulo = {o.label: o.probability for o in res.markets["corners-ou"].outcomes}
        for L in LINHAS_ESCANTEIOS:
            bins[("escanteios", L)] = por_rotulo[f"Over {L}"]
    if portao_car:
        por_rotulo = {o.label: o.probability for o in res.markets["cards-ou"].outcomes}
        for L in LINHAS_CARTOES:
            bins[("cartoes", L)] = por_rotulo[f"Over {L}"]
    return um_x_dois, bins


def rodar() -> None:
    t0 = time.time()
    partidas = v0.carregar_partidas()
    lados, gols_tempo = v0.carregar_lados(), v0.carregar_gols_por_tempo()
    motor = v0.MotorV0Offline(partidas, lados, gols_tempo)
    qual = qualidade_por_competicao_temporada(partidas)
    qual.to_csv(PASTA_DADOS / "qualidade_competicao_temporada.csv", index=False, encoding="utf-8")
    portoes = {(r.competition_id, r.season_id): (bool(r.portao_escanteios), bool(r.portao_cartoes)) for r in qual.itertuples()}
    print(f"{len(partidas)} partidas; configuração v0: {motor.config}")

    freq = FrequenciaLiga()
    linhas_1x2, linhas_bin, linhas_placar, avaliadas = [], [], [], []
    i = 0
    total = len(partidas)
    while i < total:
        # Grupo com exatamente o mesmo instante: prevê TODOS antes de atualizar as contagens (sem vazamento).
        j = i
        while j < total and partidas[j].date == partidas[i].date:
            j += 1
        grupo = partidas[i:j]
        pendentes = []
        for p in grupo:
            esc, car = portoes[(p.competition_id, p.season_id)]
            y1x2, reais = resultados_reais(p, esc, car)
            res = motor.prever(p)
            if res is not None:
                p1x2, pbin = probabilidades_v0(res, esc, car)
                comp = p.competition_id
                meta = {"match_id": p.id, "competition_id": comp, "competition": p.competition_name, "season_id": p.season_id,
                        "season": p.season_name, "format": p.format, "date": p.date.isoformat()}
                fh = freq.p_1x2(comp)
                linhas_1x2.append({**meta, "y": y1x2,
                                   "v0_c": p1x2[0], "v0_e": p1x2[1], "v0_f": p1x2[2],
                                   "ig_c": 1 / 3, "ig_e": 1 / 3, "ig_f": 1 / 3,
                                   "fr_c": fh[0], "fr_e": fh[1], "fr_f": fh[2]})
                for chave, y in reais.items():
                    linhas_bin.append({**meta, "mercado": chave[0], "linha": chave[1], "y": int(y),
                                       "v0": pbin[chave], "ig": 0.5, "fr": freq.p_bin(comp, chave)})
                m = res.matrix
                h, a = p.home_score, p.away_score
                celulas = sorted(((m.matrix[x][y_], (x, y_)) for x in range(m.max_goals + 1) for y_ in range(m.max_goals + 1)), reverse=True)
                alvo = m.matrix[h][a] if h <= m.max_goals and a <= m.max_goals else 0.0
                linhas_placar.append({**meta, "v0": alvo, "ig": 1 / N_PLACARES, "fr": freq.p_placar(comp, h, a),
                                      "v0_top1": int(celulas[0][1] == (h, a)), "v0_top3": int((h, a) in [c[1] for c in celulas[:3]])})
                avaliadas.append({**meta, "n_prior_casa": res.n_prior_home, "n_prior_fora": res.n_prior_away,
                                  "estavel": int(min(res.n_prior_home, res.n_prior_away) >= MINIMO_ESTAVEL),
                                  "lambda_casa": res.lambda_home, "lambda_fora": res.lambda_away,
                                  "gols_casa": h, "gols_fora": a, "xg_regra": classificar_xg(p),
                                  "ataque_casa": res.home_strength.attack_strength, "ataque_fora": res.away_strength.attack_strength,
                                  "defesa_casa": res.home_strength.defense_strength, "defesa_fora": res.away_strength.defense_strength})
            pendentes.append((p, y1x2, reais))
        # Só agora o grupo entra nas contagens do baseline (escanteios/cartões só se a competição+temporada tem dado útil).
        for p, y1x2, reais in pendentes:
            freq.atualizar(p.competition_id, y1x2, reais, p.home_score, p.away_score)
        i = j
        if (i // 1) % 1000 < len(grupo):
            print(f"  {i}/{total} partidas processadas ({time.time() - t0:.0f}s)")

    pd.DataFrame(linhas_1x2).to_parquet(PASTA_DADOS / "previsoes_1x2.parquet", index=False)
    pd.DataFrame(linhas_bin).to_parquet(PASTA_DADOS / "previsoes_binarios.parquet", index=False)
    pd.DataFrame(linhas_placar).to_parquet(PASTA_DADOS / "previsoes_placar.parquet", index=False)
    pd.DataFrame(avaliadas).to_parquet(PASTA_DADOS / "partidas_avaliadas.parquet", index=False)
    print(f"Concluído em {time.time() - t0:.0f}s. Partidas com previsão v0: {len(avaliadas)} de {total}.")


if __name__ == "__main__":
    rodar()
