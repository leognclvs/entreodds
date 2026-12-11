"""Jogos de exemplo para `tests_ausente.py` (regra "v0c-xg"). Objetos simples com os mesmos atributos que o coletor lê de `catalog.Match`; sem banco.

Mais recente primeiro. Casos cobertos: jogo completo com xG; jogo completo SEM xG; jogo sem nenhuma estatística; jogo PARCIAL (só chutes)."""
from types import SimpleNamespace as NS


def _jogo(id_, casa, fora, gc, gf, xg=(0, 0), chutes=(0, 0), alvo=(0, 0), posse=(0, 0), escanteios=(0, 0), faltas=(0, 0), passes=(0, 0), amarelos=(0, 0)):
    return NS(
        id=id_, home_team_name=casa, away_team_name=fora, home_score=gc, away_score=gf,
        home_xg=xg[0], away_xg=xg[1], home_shots=chutes[0], away_shots=chutes[1],
        home_shots_on_target=alvo[0], away_shots_on_target=alvo[1], home_possession=posse[0], away_possession=posse[1],
        home_corners=escanteios[0], away_corners=escanteios[1], home_fouls=faltas[0], away_fouls=faltas[1],
        home_passes=passes[0], away_passes=passes[1], home_yellow_cards=amarelos[0], away_yellow_cards=amarelos[1],
    )


JOGOS = [
    # g1: completo, com xG
    _jogo("g1", "A", "C", 2, 1, xg=(1.8, 0.9), chutes=(14, 9), alvo=(5, 3), posse=(55, 45), escanteios=(6, 4), faltas=(11, 13), passes=(450, 380), amarelos=(2, 1)),
    # g2: completo (tem chutes e posse), SEM xG; amarelos 0x0 = zero de verdade
    _jogo("g2", "D", "A", 0, 0, chutes=(8, 12), alvo=(2, 4), posse=(40, 60), escanteios=(3, 7), faltas=(10, 9), passes=(300, 500)),
    # g3: sem nenhuma estatística (só placar)
    _jogo("g3", "A", "B", 1, 3),
    # g4: completo, com xG
    _jogo("g4", "B", "C", 2, 0, xg=(1.2, 0.5), chutes=(12, 7), alvo=(4, 2), posse=(52, 48), escanteios=(5, 5), faltas=(12, 12), passes=(400, 420), amarelos=(1, 2)),
    # g5: completo, com xG
    _jogo("g5", "C", "D", 1, 1, xg=(0.9, 1.1), chutes=(10, 10), alvo=(3, 3), posse=(50, 50), escanteios=(4, 4), faltas=(14, 15), passes=(380, 390), amarelos=(3, 1)),
    # g6: PARCIAL: só chutes (sem posse, xG, escanteios, faltas, passes e amarelos)
    _jogo("g6", "B", "D", 0, 1, chutes=(9, 11)),
]


# ── Caminho do Sofascore (`apps.sofascore.collector`): eventos e estatísticas no formato da API ────────────────────────────────────────────────
def _item(nome, casa, fora):
    return {"name": nome, "homeValue": casa, "awayValue": fora}


def _stats(*itens):
    return [{"period": "ALL", "groups": [{"statisticsItems": list(itens)}]}]


def _ev(id_, casa_id, gc, gf):
    return {"id": id_, "homeTeam": {"id": casa_id}, "awayTeam": {"id": 3 - casa_id if casa_id in (1, 2) else 2}, "homeScore": {"current": gc}, "awayScore": {"current": gf}}


# Time A = id 1 (mais recente primeiro). e1: completo com xG; e2: completo SEM xG (sem a chave de amarelos); e3: sem nenhuma estatística; e4 e e5: completos com xG.
EVENTOS_SOFA = [_ev(101, 1, 2, 1), _ev(102, 2, 0, 0), _ev(103, 1, 1, 3), _ev(104, 1, 1, 1), _ev(105, 2, 0, 1)]
STATS_SOFA = {
    "event-stats:101": _stats(_item("Ball possession", "55%", "45%"), _item("Total shots", 14, 9), _item("Shots on target", 5, 3), _item("Corner kicks", 6, 4),
                              _item("Yellow cards", 2, 1), _item("Expected goals", "1.80", "0.90")),
    "event-stats:102": _stats(_item("Ball possession", "40%", "60%"), _item("Total shots", 8, 12), _item("Shots on target", 2, 4), _item("Corner kicks", 3, 7)),
    "event-stats:103": [],
    "event-stats:104": _stats(_item("Ball possession", "50%", "50%"), _item("Total shots", 10, 10), _item("Shots on target", 3, 3), _item("Corner kicks", 4, 4),
                              _item("Yellow cards", 1, 1), _item("Expected goals", "1.00", "1.20")),
    "event-stats:105": _stats(_item("Ball possession", "45%", "55%"), _item("Total shots", 9, 11), _item("Shots on target", 3, 5), _item("Corner kicks", 5, 6),
                              _item("Yellow cards", 3, 2), _item("Expected goals", "0.40", "0.70")),
}
