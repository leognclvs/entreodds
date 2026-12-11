"""
Monta `apps.predictions.engine.TeamAggregatedStats` a partir de dados REAIS
do Sofascore (mesmo cache de sempre — ver `client.py`) — o equivalente do
`apps.predictions.collector` (que lê `apps.catalog.Match`), mas pra quando o
catálogo próprio não tem a partida (é o caso desde que o catálogo deixou de
ser alimentado — ver `apps.sofascore`).

Cada partida recente de um time exige uma chamada extra
(`/event/{id}/statistics`), mas ela é CACHEADA sob a mesma chave
(`event-stats:{id}`) que `FixtureDetailView` já usa — abrir a página de
qualquer uma dessas partidas manualmente não gasta chamada de novo, e
vice-versa.
"""

from __future__ import annotations

from apps.predictions import collector as predictions_collector
from apps.predictions import engine

from . import client
from .transform import regular_goals

#: Quantas partidas recentes de cada time entram na amostra — mais que isso
#: e o custo (uma chamada de rede por partida "fria") cresce rápido demais
#: pra pouco ganho de precisão estatística.
MAX_PARTIDAS_AMOSTRA = 8

_STAT_NAME_MAP = {
    "ball possession": "possession",
    "total shots": "shots",
    "shots on target": "shots_on_target",
    "corner kicks": "corners",
    "yellow cards": "yellow_cards",
    "expected goals": "xg",
    "goalkeeper saves": "saves",
}


def _pct_or_num(value) -> float:
    if isinstance(value, str):
        value = value.replace("%", "").strip()
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _resultado(gols_pro: int, gols_contra: int) -> str:
    if gols_pro > gols_contra:
        return "W"
    if gols_pro < gols_contra:
        return "L"
    return "D"


def _extrair_stats_time(statistics: list, lado: str) -> dict:
    """`lado` = "home" ou "away" — extrai só as estatísticas do time daquele lado do grupo "ALL" (jogo inteiro)."""
    grupos = next((s.get("groups") or [] for s in statistics or [] if s.get("period") == "ALL"), None)
    if grupos is None and statistics:
        grupos = statistics[0].get("groups") or []
    out = {}
    for grupo in grupos or []:
        for item in grupo.get("statisticsItems", []) or []:
            campo = _STAT_NAME_MAP.get((item.get("name") or "").lower())
            if not campo:
                continue
            chave_valor = "homeValue" if lado == "home" else "awayValue"
            chave_bruta = "home" if lado == "home" else "away"
            out[campo] = _pct_or_num(item.get(chave_valor, item.get(chave_bruta)))
    return out


def fetch_recent_finished_events(team_id: int, limit: int = MAX_PARTIDAS_AMOSTRA) -> list[dict]:
    """Últimas partidas ENCERRADAS de um time, mais recente primeiro."""
    eventos = client.load_team_events(team_id, upcoming=False)
    finalizados = [e for e in eventos if (e.get("status") or {}).get("type") == "finished"]
    finalizados.sort(key=lambda e: e.get("startTimestamp") or 0, reverse=True)
    return finalizados[:limit]


def _aplicar_regra_ausente(resultado: engine.TeamAggregatedStats, stats_por_jogo: list, decay_factor: float) -> engine.TeamAggregatedStats:
    """Regra "v0c-xg" (mesma chave `PREDICTION_STATS_MISSING_RULE` e mesma regra de `apps.predictions.collector`, ver o bloco de comentário lá): estatística
    ausente não vira zero. Jogo sem estatística coletada, ou com a soma dos dois lados = 0, não entra na média daquela estatística (amarelos 0×0 contam
    como zero real só em jogo completo, com chutes e posse). A média de liga deste caminho só traz gols (xG e chutes da liga ficam nos padrões, como antes)."""
    n = len(stats_por_jogo)
    if not n:
        return resultado
    soma = dict.fromkeys(("xg", "xga", "shots", "sot", "corners", "yellow", "possession"), 0.0)
    cont = dict.fromkeys(soma, 0)
    wxg = wxga = wpeso = 0.0
    for i, (t, a) in enumerate(stats_por_jogo):
        def tem(chave):
            return t.get(chave, 0.0) + a.get(chave, 0.0) > 0
        peso = decay_factor**i
        completo = tem("shots") and tem("possession")
        if tem("xg"):
            soma["xg"] += t.get("xg", 0.0)
            soma["xga"] += a.get("xg", 0.0)
            wxg += t.get("xg", 0.0) * peso
            wxga += a.get("xg", 0.0) * peso
            wpeso += peso
            cont["xg"] += 1
        for chave, campo, valido in (("shots", "shots", tem("shots")), ("sot", "shots_on_target", tem("shots_on_target")), ("corners", "corners", tem("corners")),
                                     ("yellow", "yellow_cards", completo or tem("yellow_cards")), ("possession", "possession", tem("possession"))):
            if valido:
                soma[chave] += t.get(campo, 0.0)
                cont[chave] += 1

    def total(chave, base=None):
        base = base or chave
        return soma[chave] / cont[base] * n if cont[base] else 0.0

    peso_total = sum(decay_factor**i for i in range(n)) or 1
    resultado.xg_total = round(total("xg"), 2)
    resultado.xga_total = round(total("xga", "xg"), 2)
    resultado.weighted_xg = round(wxg / wpeso * peso_total, 2) if wpeso else 0.0
    resultado.weighted_xga = round(wxga / wpeso * peso_total, 2) if wpeso else 0.0
    resultado.shots_total = total("shots")
    resultado.shots_on_target_total = total("sot")
    resultado.corners_for = total("corners")
    resultado.yellow_cards_total = total("yellow")
    resultado.possession_avg = round(soma["possession"] / cont["possession"], 1) if cont["possession"] else 0
    resultado.xg_available = cont["xg"] >= predictions_collector.MIN_JOGOS_XG
    resultado.shots_available = cont["shots"] > 0
    resultado.possession_available = cont["possession"] > 0
    return resultado


def collect_team_stats(events: list[dict], team_id: int, team_name: str, decay_factor: float = 0.90, stats_cache: dict | None = None) -> engine.TeamAggregatedStats:
    """Mesma forma de saída que `apps.predictions.collector.collect_team_stats`, só que a partir de eventos do Sofascore (já filtrados/ordenados pelo chamador — mais recente primeiro)."""
    resultado = engine.TeamAggregatedStats(team_name=team_name, matches_played=len(events))
    if not events:
        return resultado

    gols_marcados = gols_sofridos = xg_total = xga_total = 0.0
    finalizacoes = finalizacoes_alvo = 0.0
    escanteios_pro = amarelos = 0.0
    posse_soma = 0.0
    zeros_sofridos = 0
    forma: list[str] = []
    xg_ponderado = xga_ponderado = 0.0
    stats_por_jogo: list[tuple[dict, dict]] = []   # só lido pela regra `v0c-xg` (desligada: sem efeito)

    for i, ev in enumerate(events):
        home = ev.get("homeTeam") or {}
        em_casa = home.get("id") == team_id
        lado = "home" if em_casa else "away"
        adversario_lado = "away" if em_casa else "home"

        # `regular_goals`: tempo normal + prorrogação. O `current` da fonte soma os gols da disputa de pênaltis e não pode ser usado.
        gols_time = regular_goals(ev.get("homeScore") if em_casa else ev.get("awayScore")) or 0
        gols_adv = regular_goals(ev.get("awayScore") if em_casa else ev.get("homeScore")) or 0

        chave = f"event-stats:{ev['id']}"
        if stats_cache is not None and chave in stats_cache:
            stats_brutas = stats_cache[chave]  # pré-carregado em UMA consulta (ver services.gerar_previsao_sofascore)
        else:
            try:
                stats_brutas, _, _ = client.get_cached(chave, lambda ev=ev: client.load_event_statistics(ev["id"]), "event")
            except client.SofascoreError:
                stats_brutas = []
        stats_time = _extrair_stats_time(stats_brutas, lado)
        stats_adv = _extrair_stats_time(stats_brutas, adversario_lado)
        stats_por_jogo.append((stats_time, stats_adv))

        xg_time = stats_time.get("xg", 0.0)
        xg_adv = stats_adv.get("xg", 0.0)

        gols_marcados += gols_time
        gols_sofridos += gols_adv
        xg_total += xg_time
        xga_total += xg_adv
        finalizacoes += stats_time.get("shots", 0.0)
        finalizacoes_alvo += stats_time.get("shots_on_target", 0.0)
        escanteios_pro += stats_time.get("corners", 0.0)
        amarelos += stats_time.get("yellow_cards", 0.0)
        posse_soma += stats_time.get("possession", 0.0)
        if gols_adv == 0:
            zeros_sofridos += 1

        forma.append(_resultado(gols_time, gols_adv))
        peso = decay_factor**i
        xg_ponderado += xg_time * peso
        xga_ponderado += xg_adv * peso

    n = len(events)
    resultado.goals_scored = gols_marcados
    resultado.goals_conceded = gols_sofridos
    resultado.xg_total = round(xg_total, 2)
    resultado.xga_total = round(xga_total, 2)
    resultado.shots_total = finalizacoes
    resultado.shots_on_target_total = finalizacoes_alvo
    resultado.corners_for = escanteios_pro
    resultado.yellow_cards_total = amarelos
    resultado.clean_sheets = zeros_sofridos
    # Sofascore não separa gols por tempo sem uma chamada extra de incidentes
    # por partida — metade do total marcado/sofrido em cada tempo é uma
    # aproximação razoável (o motor só usa isso pros mercados de 1º/2º
    # tempo, que já são um detalhe secundário frente aos mercados principais).
    resultado.first_half_goals_scored = gols_marcados / 2
    resultado.first_half_goals_conceded = gols_sofridos / 2
    resultado.second_half_goals_scored = gols_marcados / 2
    resultado.second_half_goals_conceded = gols_sofridos / 2
    resultado.possession_avg = round(posse_soma / n, 1) if n else 0
    resultado.recent_form = forma[:5]
    resultado.weighted_xg = round(xg_ponderado, 2)
    resultado.weighted_xga = round(xga_ponderado, 2)
    if predictions_collector.regra_ausente_ativa():
        resultado = _aplicar_regra_ausente(resultado, stats_por_jogo, decay_factor)
    return resultado


def collect_league_averages(events_amostra: list[dict]) -> engine.LeagueAverages:
    """Médias a partir da própria amostra de partidas coletada (sem depender de uma liga rastreada) — total dos DOIS times por partida."""
    finalizados = [e for e in events_amostra if e.get("homeScore") and e.get("awayScore")]
    if not finalizados:
        return engine.LeagueAverages()
    n = len(finalizados)
    gols = sum((regular_goals(e["homeScore"]) or 0) + (regular_goals(e["awayScore"]) or 0) for e in finalizados)
    return engine.LeagueAverages(goals_per_game=round(gols / n, 2) or 2.7)
