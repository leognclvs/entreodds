"""Resultados DECRETADOS (W.O. e decisões de entidade) numa camada de LEITURA (H67): nada é gravado no banco.

Por que fora do banco: a coleta relê cada partida da fonte; o que fosse corrigido à mão em `Match` seria desfeito na próxima leitura. Aqui o
resultado decretado fica em código (como `visibility.DEFINITIVE_CANCELLATION_IDS`) e é aplicado SÓ onde faz sentido:
  * apresentação: o rótulo "W.O. 3×0 (decisão da Conmebol)" no lugar de "Adiada"/"Agendada" (campo `walkover` das APIs de partidas);
  * classificação do catálogo (`standings.aggregate_standings`): pontos, vitórias/derrotas, gols e saldo conforme a decisão.
No W.O. sem jogo disputado, a linha de `Match` continua `scheduled` com 0 x 0, e as demais leituras (forças de ataque e defesa, médias de
liga, Elo, estatísticas de time e jogador, correlação, rankings, Destaques, experimentos e lacrado) filtram `status = 'finished'` e, por
isso, nunca o enxergam. Os testes de `tests_decreed.py` garantem isso camada por camada.
Quando houve jogo em campo (Union x Bochum 2024/25), o registro encerrado preserva o placar e as estatísticas disputadas. O placar
administrativo substitui somente os totais da classificação, o retrospecto oficial e a apresentação, com explicação da decisão.
"""
from types import SimpleNamespace

# id Sofascore -> resultado decretado. Placar na orientação da partida do banco (mandante x visitante).
DECREED_RESULTS = {
    12499586: {                      # Union Berlin x Bochum, Bundesliga 2024/25, rodada 14
        "home_score": 0, "away_score": 2, "decided_by": "DFB", "decided_on": "2025-01-09",
        "label": "Decisão da DFB",
        "reason": "Em campo: 1×1. Resultado oficial: 0×2 para o Bochum por decisão da DFB, confirmada em 28/04/2025. As estatísticas descrevem o jogo disputado.",
        "source_url": "https://www.dfb.de/news/schiedsgericht-bestaetigt-sportgerichtsurteil-nach-feuerzeugwurf/",
    },
    15832760: {                      # Libertadores 2026, grupo A, rodada 4: Independiente Medellín x Flamengo
        "home_score": 0, "away_score": 3, "decided_by": "Conmebol", "decided_on": "2026-05-21", "abandoned_on": "2026-05-07",
        "reason": "Jogo abandonado em 07/05/2026 por tumulto da torcida; W.O. 3×0 para o Flamengo decretado pela Conmebol em 21/05/2026.",
    },
}


def decreed_info(sofascore_id):
    return DECREED_RESULTS.get(sofascore_id)


def label(info):
    """"W.O. 3×0 (decisão da Conmebol)": placar do vencedor primeiro."""
    if info.get('label'):
        return info['label']
    hi, lo = max(info["home_score"], info["away_score"]), min(info["home_score"], info["away_score"])
    return f"W.O. {hi}×{lo} (decisão da {info['decided_by']})"


def walkover_payload(sofascore_id):
    """Bloco aditivo `walkover` das APIs de partidas (None quando a partida não tem resultado decretado)."""
    info = DECREED_RESULTS.get(sofascore_id)
    if not info:
        return None
    return {"home_score": info["home_score"], "away_score": info["away_score"], "label": label(info), "decided_by": info["decided_by"],
            "decided_on": info["decided_on"], "reason": info["reason"]}


def standings_score(match):
    """Official table result; keep the played score on the original match."""
    info = decreed_info(getattr(match, 'sofascore_id', None))
    return (info['home_score'], info['away_score']) if info else (match.home_score, match.away_score)


def pseudo_matches(matches):
    """Partidas decretadas que devem entrar na CLASSIFICAÇÃO de `matches` (mesma competição, temporada e grupo) e ainda não estão encerradas no banco.
    Objetos leves (não são `Match`), marcados com `decreed = True`."""
    ids = list(DECREED_RESULTS)
    if not ids or not matches:
        return []
    from .models import Match
    triples = {(m.competition_id, m.season_id, m.group_name or "") for m in matches}
    out = []
    for g in Match.objects.filter(sofascore_id__in=ids).exclude(status="finished"):
        if (g.competition_id, g.season_id, g.group_name or "") not in triples:
            continue
        info = DECREED_RESULTS[g.sofascore_id]
        out.append(SimpleNamespace(id=g.id, decreed=True, competition_id=g.competition_id, season_id=g.season_id, group_name=g.group_name,
                                   home_team_id=g.home_team_id, away_team_id=g.away_team_id, home_team_name=g.home_team_name, away_team_name=g.away_team_name,
                                   home_score=info["home_score"], away_score=info["away_score"], status="finished"))
    return out
