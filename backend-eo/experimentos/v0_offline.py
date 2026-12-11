"""
Motor v0 (o motor ATUAL, sem nenhuma mudança) rodando OFFLINE sobre os arquivos extraídos.

Objetivo: permitir o backtest walk-forward de milhares de jogos sem consultar o Neon. Para não
medir "outro" modelo, este módulo:
  * REUSA `apps.predictions.engine` (as fórmulas reais, sem copiar);
  * REPLICA linha a linha o que `predictions/collector.py` + `predictions/services.py` fazem
    com o banco (quais jogos entram, mínimo de 2 jogos, contexto casa/fora, arredondamentos,
    tratamento de "sem dado" como 0).
A fidelidade é verificada por `verificar_paridade.py`, que compara este código com
`gerar_previsao_partida` rodando no banco, em jogos sorteados.

IMPORTANTE (decisão do usuário, etapa a): aqui o dado é usado COMO O MOTOR ATUAL O USA, isto é,
xG ausente continua entrando como 0. As correções (xG = None, etc.) são etapas seguintes e viram
opções à parte, para a ablação mostrar o ganho de cada uma.

Sem vazamento do futuro: para prever a partida M (data D) só entram partidas da MESMA competição
e temporada com data ESTRITAMENTE anterior a D (mesmo filtro `date__lt` do serviço real).
"""
from __future__ import annotations

import bisect
import csv
import json
import math
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

RAIZ_BACKEND = Path(__file__).resolve().parents[1]
if str(RAIZ_BACKEND) not in sys.path:
    sys.path.insert(0, str(RAIZ_BACKEND))

from apps.predictions import engine  # noqa: E402  (módulo puro: não precisa do Django)

PASTA_DADOS = Path(__file__).resolve().parent / "dados"

#: Mínimo de partidas anteriores de cada time (valor do serviço real, `services.MINIMO_PARTIDAS`).
#: É um valor herdado do código atual (chute, sem evidência); a auditoria o aponta como muito baixo.
MINIMO_PARTIDAS = 2


def _num(texto: str) -> float:
    """Texto do CSV -> número. Vazio vira 0.0, igual ao `valor or 0` do coletor."""
    if texto is None or texto == "":
        return 0.0
    return float(texto)


@dataclass
class Partida:
    """Uma partida encerrada com os valores BRUTOS do banco (0 continua 0, vazio vira 0)."""

    id: str
    competition_id: str
    competition_name: str
    season_id: str
    season_name: str
    format: str
    date: datetime
    home_name: str
    away_name: str
    home_score: int
    away_score: int
    hxg: float
    axg: float
    hshots: float
    ashots: float
    hsot: float
    asot: float
    hcorners: float
    acorners: float
    hfouls: float
    afouls: float
    hyellow: float
    ayellow: float
    hpossession: float
    apossession: float
    hpasses: float
    apasses: float
    referee: str
    group_name: str
    matchday: str


def carregar_partidas(pasta: Path = PASTA_DADOS) -> list[Partida]:
    """Lê `partidas.csv` e devolve as partidas ordenadas por (data, id)."""
    saida: list[Partida] = []
    with (pasta / "partidas.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            saida.append(Partida(
                id=r["id"], competition_id=r["competition_id"], competition_name=r["competition_name"],
                season_id=r["season_id"], season_name=r["season_name"], format=r["format"],
                date=datetime.fromisoformat(r["date"]),
                home_name=r["home_team_name"], away_name=r["away_team_name"],
                home_score=int(_num(r["home_score"])), away_score=int(_num(r["away_score"])),
                hxg=_num(r["home_xg"]), axg=_num(r["away_xg"]),
                hshots=_num(r["home_shots"]), ashots=_num(r["away_shots"]),
                hsot=_num(r["home_shots_on_target"]), asot=_num(r["away_shots_on_target"]),
                hcorners=_num(r["home_corners"]), acorners=_num(r["away_corners"]),
                hfouls=_num(r["home_fouls"]), afouls=_num(r["away_fouls"]),
                hyellow=_num(r["home_yellow_cards"]), ayellow=_num(r["away_yellow_cards"]),
                hpossession=_num(r["home_possession"]), apossession=_num(r["away_possession"]),
                hpasses=_num(r["home_passes"]), apasses=_num(r["away_passes"]),
                referee=r["referee_name"], group_name=r["group_name"], matchday=r["matchday"],
            ))
    saida.sort(key=lambda p: (p.date, p.id))
    return saida


def carregar_lados(pasta: Path = PASTA_DADOS) -> dict[tuple[str, str], dict]:
    """`{(match_id, 'home'|'away'): {big_chances, big_chances_scored, saves, big_saves}}`."""
    saida = {}
    with (pasta / "lados_jogadores.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            saida[(r["match_id"], r["side"])] = {k: _num(r[k]) for k in ("big_chances", "big_chances_scored", "saves", "big_saves")}
    return saida


def carregar_gols_por_tempo(pasta: Path = PASTA_DADOS) -> dict[tuple[str, str], list[int]]:
    """`{(match_id, lado): [1ºT a favor, 1ºT contra, 2ºT a favor, 2ºT contra]}`."""
    saida = {}
    with (pasta / "gols_por_tempo.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            saida[(r["match_id"], r["side"])] = [int(r["h1_pro"]), int(r["h1_contra"]), int(r["h2_pro"]), int(r["h2_contra"])]
    return saida


def carregar_config_v0(pasta: Path = PASTA_DADOS) -> engine.PredictionSettingsData:
    """
    Pesos e parâmetros do motor v0. Se `config_v0.json` existir (gravado pela verificação de
    paridade a partir da linha real de `PredictionSettings` no Neon), usa-o; senão usa os
    padrões do código, que a auditoria confirmou serem iguais aos do banco.
    """
    arq = pasta / "config_v0.json"
    if arq.exists():
        dados = json.loads(arq.read_text(encoding="utf-8"))
        return engine.PredictionSettingsData(**dados)
    return engine.PredictionSettingsData()


def agregar_time(
    partidas_desc: list[Partida], nome_time: str, lados: dict, gols_tempo: dict, decay_factor: float = 0.90,
) -> engine.TeamAggregatedStats:
    """
    Réplica de `collector.collect_team_stats`. `partidas_desc` = jogos encerrados anteriores
    do time, do MAIS RECENTE para o mais antigo (a ordem define o decaimento e a forma).
    """
    r = engine.TeamAggregatedStats(team_name=nome_time, matches_played=len(partidas_desc))
    if not partidas_desc:
        return r
    gm = gs = xg = xga = 0.0
    fin = fin_alvo = esc_pro = esc_contra = faltas = amarelos = posse = 0.0
    zeros = 0
    gc = gcc = ds = dd = passes = 0.0
    g1p = g1c = g2p = g2c = 0.0
    forma: list[str] = []
    xgp = xgap = 0.0
    for i, m in enumerate(partidas_desc):
        casa = m.home_name == nome_time
        g_time, g_adv = (m.home_score, m.away_score) if casa else (m.away_score, m.home_score)
        x_time, x_adv = (m.hxg, m.axg) if casa else (m.axg, m.hxg)
        gm += g_time
        gs += g_adv
        xg += x_time
        xga += x_adv
        fin += m.hshots if casa else m.ashots
        fin_alvo += m.hsot if casa else m.asot
        esc_pro += m.hcorners if casa else m.acorners
        esc_contra += m.acorners if casa else m.hcorners
        faltas += m.hfouls if casa else m.afouls
        amarelos += m.hyellow if casa else m.ayellow
        posse += m.hpossession if casa else m.apossession
        passes += m.hpasses if casa else m.apasses
        if g_adv == 0:
            zeros += 1
        lado = "home" if casa else "away"
        s = lados.get((m.id, lado))
        if s:
            gc += s["big_chances"]
            gcc += s["big_chances_scored"]
            ds += s["saves"]
            dd += s["big_saves"]
        t = gols_tempo.get((m.id, lado))
        if t:
            g1p += t[0]
            g1c += t[1]
            g2p += t[2]
            g2c += t[3]
        forma.append("W" if g_time > g_adv else "L" if g_time < g_adv else "D")
        peso = decay_factor ** i
        xgp += x_time * peso
        xgap += x_adv * peso
    n = len(partidas_desc)
    r.goals_scored, r.goals_conceded = gm, gs
    r.xg_total, r.xga_total = round(xg, 2), round(xga, 2)
    r.shots_total, r.shots_on_target_total = fin, fin_alvo
    r.big_chances_total, r.big_chances_scored_total = gc, gcc
    r.big_saves_total, r.gk_saves_total = dd, ds
    r.passes_total = passes
    r.corners_for, r.corners_against = esc_pro, esc_contra
    r.fouls_total, r.yellow_cards_total = faltas, amarelos
    r.clean_sheets = zeros
    r.first_half_goals_scored, r.first_half_goals_conceded = g1p, g1c
    r.second_half_goals_scored, r.second_half_goals_conceded = g2p, g2c
    r.possession_avg = round(posse / n, 1) if n else 0
    r.recent_form = forma[:5]
    r.weighted_xg, r.weighted_xga = round(xgp, 2), round(xgap, 2)
    return r


def medias_liga(anteriores: list[Partida]) -> engine.LeagueAverages:
    """Réplica de `collector.collect_league_averages` (note o `or 2.7`: média 0 de xG vira 2.7)."""
    if not anteriores:
        return engine.LeagueAverages()
    n = len(anteriores)
    gols = sum(m.home_score + m.away_score for m in anteriores)
    xg = sum(m.hxg + m.axg for m in anteriores)
    fin = sum(m.hshots + m.ashots for m in anteriores)
    return engine.LeagueAverages(
        goals_per_game=round(gols / n, 2) or 2.7,
        xg_per_game=round(xg / n, 2) or 2.7,
        shots_per_game=round(fin / n, 2) or 24.0,
    )


@dataclass
class ResultadoV0:
    """Saída do motor v0 para uma partida (o que o backtest precisa guardar)."""

    match_id: str
    n_prior_home: int
    n_prior_away: int
    lambda_home: float
    lambda_away: float
    home_strength: engine.TeamStrength
    away_strength: engine.TeamStrength
    matrix: engine.ScoreMatrix
    markets: dict  # id do mercado -> MarketPrediction


class MotorV0Offline:
    """Percorre as partidas em ordem de data e devolve a previsão v0 de cada uma (só com o passado)."""

    def __init__(self, partidas: list[Partida], lados: dict, gols_tempo: dict, config: engine.PredictionSettingsData | None = None):
        self.partidas = partidas
        self.lados = lados
        self.gols_tempo = gols_tempo
        self.config = config or carregar_config_v0()
        # Agrupa por (competição, temporada), já em ordem de data crescente.
        self.grupos: dict[tuple[str, str], list[Partida]] = defaultdict(list)
        for p in partidas:
            self.grupos[(p.competition_id, p.season_id)].append(p)
        self._datas = {k: [p.date for p in v] for k, v in self.grupos.items()}

    def anteriores(self, p: Partida) -> list[Partida]:
        """Partidas da mesma competição+temporada com data ESTRITAMENTE anterior, da mais recente à mais antiga."""
        chave = (p.competition_id, p.season_id)
        corte = bisect.bisect_left(self._datas[chave], p.date)  # primeiro índice com data >= p.date
        return list(reversed(self.grupos[chave][:corte]))

    def prever(self, p: Partida) -> ResultadoV0 | None:
        todas = self.anteriores(p)
        casa = [m for m in todas if p.home_name in (m.home_name, m.away_name)]
        fora = [m for m in todas if p.away_name in (m.home_name, m.away_name)]
        casa_mandante = [m for m in casa if m.home_name == p.home_name] or casa
        fora_visitante = [m for m in fora if m.away_name == p.away_name] or fora
        if len(casa) < MINIMO_PARTIDAS or len(fora) < MINIMO_PARTIDAS:
            return None
        c = self.config
        d = c.decay_factor
        hs = engine.calculate_team_strength(agregar_time(casa, p.home_name, self.lados, self.gols_tempo, d),
                                            agregar_time(casa_mandante, p.home_name, self.lados, self.gols_tempo, d),
                                            medias_liga(todas), c)
        as_ = engine.calculate_team_strength(agregar_time(fora, p.away_name, self.lados, self.gols_tempo, d),
                                             agregar_time(fora_visitante, p.away_name, self.lados, self.gols_tempo, d),
                                             medias_liga(todas), c)
        lh, la = engine.calculate_lambdas(hs, as_, medias_liga(todas), c.home_advantage_factor)
        matriz = engine.build_score_matrix(lh, la)
        mercados = engine.generate_all_markets(matriz, hs, as_, p.home_name, p.away_name)
        return ResultadoV0(p.id, len(casa), len(fora), lh, la, hs, as_, matriz, {m.id: m for m in mercados})


def p_over_total(matriz: engine.ScoreMatrix, linha: float) -> float:
    """P(gols totais > linha) lido da matriz do motor (mesma função interna do motor)."""
    return engine._total_goals_over_prob(matriz, linha)


def p_over_time(matriz: engine.ScoreMatrix, lado: str, linha: float) -> float:
    return engine._team_goals_over_prob(matriz, lado, linha)


def p_over_poisson(lam: float, linha: float) -> float:
    """P(Poisson(lam) > linha) como o motor calcula escanteios/cartões (`1 - cdf(floor(linha))`)."""
    return 1 - engine.poisson_cdf(lam, math.floor(linha))
