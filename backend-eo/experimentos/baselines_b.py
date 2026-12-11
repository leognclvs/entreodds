"""
Baselines fortes (etapa b) e seleção ONLINE de hiperparâmetros, tudo só com dados do passado.

1. Poisson com médias da liga (casa e fora): λ_casa e λ_fora = média de gols do mandante e do visitante da
   competição em jogos ANTERIORES (todas as temporadas anteriores da competição), com shrinkage para a média
   global (todas as competições): μ = (soma_comp + K·μ_global) / (n_comp + K), K = PSEUDO_JOGOS.
2. Rating tipo Elo para o 1X2, por time (chave = id do time; se faltar, o nome), compartilhado entre
   competições. Probabilidades 1X2 a partir da expectativa E do Elo e da taxa de empate da competição.
3. `escolher_online`: escolhe, para cada jogo, a configuração com menor perda acumulada nos jogos JÁ CONHECIDOS
   (data <= data do jogo − ATRASO), nunca olhando o futuro.

Todos os números fixos estão comentados com a origem (padrão da literatura, chute ou escolhido online).
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import timedelta

import numpy as np

#: Pseudo-jogos do shrinkage do Poisson-liga: 10 é um chute razoável (a média da competição passa a valer ~metade
#: com ~10 jogos). NÃO foi otimizado; pode ser testado online numa etapa futura.
PSEUDO_JOGOS = 10
#: Médias globais usadas só quando não existe NENHUM jogo anterior (arranque a frio): gols de mandante/visitante
#: típicos do futebol europeu (≈1,5 e ≈1,2). Valor de referência da literatura, não estimado aqui.
MU_CASA_INICIAL, MU_FORA_INICIAL = 1.5, 1.2
#: Os resultados só valem como "conhecidos" 1 dia depois do jogo (margem de segurança: um jogo pode durar ~2 h e
#: ser registrado depois). Conservador de propósito.
ATRASO = timedelta(days=1)

#: Elo: grade de hiperparâmetros escolhida ONLINE. K = velocidade de atualização (10, 20, 30; 20 é o padrão
#: clássico do Elo de futebol), HA = vantagem do mandante em pontos (40, 70, 100; ~70-100 é o usual).
ELO_GRADE = [(k, ha) for k in (10, 20, 30) for ha in (40, 70, 100)]
ELO_INICIAL = 1500.0
#: Pseudo-jogos e taxa de empate inicial do modelo de empate do Elo (25% é a taxa típica do futebol).
ELO_EMPATE_PSEUDO, ELO_EMPATE_INICIAL = 10, 0.25


def poisson_liga(partidas: list, alvo_ids: set) -> dict:
    """
    λ do baseline Poisson-liga para cada partida alvo, só com jogos anteriores (data estritamente menor).
    Devolve {match_id: (λ_casa, λ_fora)}. Processa em ordem de data; jogos de mesmo instante entram juntos DEPOIS.
    """
    saida = {}
    por_comp = defaultdict(lambda: [0, 0.0, 0.0])  # n, soma gols casa, soma gols fora
    glob = [0, 0.0, 0.0]
    i, n = 0, len(partidas)
    while i < n:
        j = i
        while j < n and partidas[j].date == partidas[i].date:
            j += 1
        grupo = partidas[i:j]
        mg_c = glob[1] / glob[0] if glob[0] else MU_CASA_INICIAL
        mg_f = glob[2] / glob[0] if glob[0] else MU_FORA_INICIAL
        for p in grupo:
            if p.id in alvo_ids:
                c = por_comp[p.competition_id]
                saida[p.id] = ((c[1] + PSEUDO_JOGOS * mg_c) / (c[0] + PSEUDO_JOGOS), (c[2] + PSEUDO_JOGOS * mg_f) / (c[0] + PSEUDO_JOGOS))
        for p in grupo:
            c = por_comp[p.competition_id]
            c[0] += 1
            c[1] += p.home_score
            c[2] += p.away_score
            glob[0] += 1
            glob[1] += p.home_score
            glob[2] += p.away_score
        i = j
    return saida


def _chave_time(id_, nome: str):
    return id_ if id_ else (f"nome:{nome}" if nome else None)


def elo_probabilidades(partidas: list, ids_times: dict) -> tuple[np.ndarray, list]:
    """
    Roda TODAS as configurações da grade do Elo sobre todas as partidas (ordem de data) e devolve:
      probs  array (len(grade), N, 3) com P(casa, empate, fora) ANTES de cada jogo (NaN se faltam nomes);
      ordem  lista de índices das partidas válidas.
    `ids_times` = {match_id: (home_team_id, away_team_id)}.
    """
    n = len(partidas)
    probs = np.full((len(ELO_GRADE), n, 3), np.nan)
    ratings = [defaultdict(lambda: ELO_INICIAL) for _ in ELO_GRADE]
    empates = defaultdict(lambda: [0, 0])  # competição -> [empates, jogos]
    i = 0
    while i < n:
        j = i
        while j < n and partidas[j].date == partidas[i].date:
            j += 1
        pendentes = []
        for k in range(i, j):
            p = partidas[k]
            hid, aid = ids_times.get(p.id, ("", ""))
            ch, ca = _chave_time(hid, p.home_name), _chave_time(aid, p.away_name)
            if ch is None or ca is None or ch == ca:
                continue
            e, t = empates[p.competition_id]
            taxa = (e + ELO_EMPATE_PSEUDO * ELO_EMPATE_INICIAL) / (t + ELO_EMPATE_PSEUDO)
            for g, (K, HA) in enumerate(ELO_GRADE):
                r = ratings[g]
                dr = r[ch] - r[ca] + HA
                E = 1.0 / (1.0 + 10 ** (-dr / 400.0))
                pe = taxa * 4 * E * (1 - E)         # empate: máximo (=taxa) quando os times se equivalem
                probs[g, k] = (E - pe / 2, pe, (1 - E) - pe / 2)
            pendentes.append((p, ch, ca))
        for p, ch, ca in pendentes:
            empates[p.competition_id][0] += p.home_score == p.away_score
            empates[p.competition_id][1] += 1
            gd = abs(p.home_score - p.away_score)
            mult = 1.0 if gd <= 1 else 1.5 if gd == 2 else (11 + gd) / 8  # multiplicador de saldo do Elo de futebol
            s = 1.0 if p.home_score > p.away_score else 0.5 if p.home_score == p.away_score else 0.0
            for g, (K, HA) in enumerate(ELO_GRADE):
                r = ratings[g]
                E = 1.0 / (1.0 + 10 ** (-(r[ch] - r[ca] + HA) / 400.0))
                delta = K * mult * (s - E)
                r[ch] += delta
                r[ca] -= delta
        i = j
    return probs, list(range(n))


def escolher_online(perdas: np.ndarray, datas: np.ndarray, padrao: int = 0) -> np.ndarray:
    """
    perdas: (k configurações × n jogos) — perda de cada configuração em cada jogo (menor é melhor).
    datas : (n,) datetime64 ordenado crescente.
    Para o jogo i escolhe a configuração com menor perda ACUMULADA nos jogos j com data_j <= data_i − ATRASO.
    Sem nenhum jogo conhecido, usa `padrao`. NUNCA usa a perda do próprio jogo nem de jogos posteriores.
    """
    k, n = perdas.shape
    escolha = np.full(n, padrao, dtype=int)
    acum = np.zeros(k)
    ponteiro = 0
    limite = np.timedelta64(int(ATRASO.total_seconds()), "s")
    for i in range(n):
        corte = datas[i] - limite
        while ponteiro < n and datas[ponteiro] <= corte:
            acum += np.nan_to_num(perdas[:, ponteiro], nan=0.0)
            ponteiro += 1
        if ponteiro > 0:
            escolha[i] = int(np.argmin(acum))
    return escolha
