"""
Motor de cálculo de classificação, artilheiros e "leitura automática" de
time — tradução (com duas correções deliberadas, ver abaixo) da lógica que,
no projeto original, vivia espalhada em `matchService.ts`/`aiInsightsService.ts`
no frontend (calculada no NAVNEGADOR, sobre os dados brutos vindos direto do
Supabase). Aqui vira uma camada de serviço no BACKEND: mesma regra de
negócio, mas centralizada, testável, e sem precisar mandar milhares de
linhas de `matches` para o navegador só para somar pontos.

Duas correções feitas ao portar (documentadas para quem for comparar com o
original):

1. **`StandingsAdjustment` agora é aplicado de verdade.** No projeto
   original, existia uma tela de admin inteira para lançar ajustes manuais
   de pontos (punição disciplinar, correção de erro de arbitragem...), mas
   nenhum código de exibição da tabela somava esse valor — o admin registrava
   o ajuste e ele nunca aparecia pra ninguém. Aqui, `aggregate_standings`
   soma `points_delta` de qualquer `StandingsAdjustment` do time na
   competição/temporada.
2. **Sem mistura de campos "soma" com campos "média".** O `RadarChart` da
   página de time original dividia um campo que é SOMA da temporada
   (`goalsFor`) por um campo que é MÉDIA por jogo (`xg`), produzindo uma
   métrica de eficiência em escala errada. Aqui, `generate_team_insight`
   sempre converte tudo para "por jogo" antes de comparar.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass, field

from datetime import date

from . import decreed

#: Campos que, ao agregar várias partidas de um time, são MÉDIA por jogo —
#: réplica exata de `AVERAGED_FIELDS` do projeto original. Tudo que NÃO está
#: nesta lista (jogos, vitórias/empates/derrotas, gols, pontos) é SOMA da
#: temporada. Confundir os dois é o tipo de bug sutil que o relatório de
#: investigação encontrou no código original (ver docstring do módulo).
#:
#: Vem de duas fontes: os campos típicos de `Match` (posse, finalizações,
#: xG...) somados direto na partida, e os campos "extras" (desarmes,
#: interceptações, cruzamentos certos, grandes chances...) que `Match` não
#: tem colunas próprias — são derivados somando `PlayerMatchStat` de todos os
#: jogadores do time naquela partida (ver `CAMPOS_JOGADOR_SOMA` e
#: `_somar_stats_de_jogadores` abaixo). Nenhum dos dois grupos é inventado:
#: os dois já existem no modelo de dados, só em tabelas diferentes.
CAMPOS_MEDIA_PARTIDA = [
    "xg", "xga", "shots", "shots_on_target", "possession",
    "corners", "fouls", "yellow_cards", "red_cards", "passes", "pass_accuracy",
]

#: Campos de `PlayerMatchStat` somados entre os jogadores de UM time em UMA
#: partida, para virar uma estatística "de time" que `Match` não guarda numa
#: coluna própria. Os campos de goleiro (`saves`, `goals_conceded`,
#: `goals_prevented`, `big_saves`, `punches`) somam naturalmente para o valor
#: do próprio goleiro, já que jogadores de linha ficam em 0 nesses campos.
CAMPOS_JOGADOR_SOMA = [
    "big_chances", "big_chances_scored", "big_chances_missed", "touches_in_box", "offsides",
    "dribbles", "dribbles_won", "duels_won", "accurate_crosses", "passes_final_third",
    "accurate_passes", "accurate_long_balls",
    "tackles", "interceptions", "clearances", "ball_losses", "fouls_suffered",
    "saves", "goals_conceded", "goals_prevented", "big_saves", "punches",
]

CAMPOS_MEDIA = CAMPOS_MEDIA_PARTIDA + CAMPOS_JOGADOR_SOMA

#: Ordem padrão de critérios de desempate quando a competição não configura
#: nada específico (`CompetitionRule`/`format_config` não cobrem isso hoje
#: no schema novo, então por enquanto este é o único critério disponível —
#: ver nota em `sort_standings`).
CRITERIOS_PADRAO = ["points", "wins", "h2h_points", "h2h_goal_diff", "h2h_goals_for", "goal_diff", "goals_for"]


@dataclass
class TeamStanding:
    """Uma linha da tabela de classificação — um time, com seus totais/médias já calculados."""

    team_id: str | None
    team_name: str
    played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_for: int = 0
    goals_against: int = 0
    points: int = 0

    xg: float = 0
    xga: float = 0
    shots: float = 0
    shots_on_target: float = 0
    possession: float = 0
    corners: float = 0
    fouls: float = 0
    yellow_cards: float = 0
    red_cards: float = 0
    passes: float = 0
    pass_accuracy: float = 0

    # ── Derivados de `PlayerMatchStat` (ver `CAMPOS_JOGADOR_SOMA`) ──────────
    big_chances: float = 0
    big_chances_scored: float = 0
    big_chances_missed: float = 0
    touches_in_box: float = 0
    offsides: float = 0
    dribbles: float = 0
    dribbles_won: float = 0
    duels_won: float = 0
    accurate_crosses: float = 0
    passes_final_third: float = 0
    accurate_passes: float = 0
    accurate_long_balls: float = 0
    tackles: float = 0
    interceptions: float = 0
    clearances: float = 0
    ball_losses: float = 0
    fouls_suffered: float = 0
    saves: float = 0
    goals_conceded: float = 0
    goals_prevented: float = 0
    big_saves: float = 0
    punches: float = 0

    #: Preenchido por `assign_zones` — cor/rótulo da faixa de classificação
    #: (Libertadores, rebaixamento...), se alguma regra se aplicar a este time.
    zone_color: str | None = None
    zone_description: str | None = None

    @property
    def goal_diff(self) -> int:
        return self.goals_for - self.goals_against


def _num(value) -> float:
    """`Decimal`/`None` → `float`, tratando ausência como 0 — os campos de estatística de `Match` são `DecimalField` e podem vir `None` em partidas sem coleta completa."""
    return float(value) if value is not None else 0.0


def sum_player_stats_by_match_side(match_ids) -> dict[tuple[str, str], dict]:
    """
    Soma `CAMPOS_JOGADOR_SOMA` de `PlayerMatchStat`, agrupado por
    (partida, lado) — devolve `{(match_id, "home"|"away"): {campo: soma}}`.

    Uma única query para todas as partidas pedidas (em vez de uma por
    partida) — quem chama normalmente já tem uma lista de dezenas de
    partidas (uma temporada inteira), então uma query em lote evita N+1.
    Import local de `PlayerMatchStat` para não criar import circular (este
    módulo é importado por `models.py` seria estranho, mas `views.py` já
    importa os dois — mantemos `standings.py` sem depender de `models` no
    nível de módulo, só dentro da função que precisa).
    """
    from django.db.models import Sum

    from .models import PlayerMatchStat

    linhas = (
        PlayerMatchStat.objects.filter(match_id__in=list(match_ids))
        .values("match_id", "team")
        .annotate(**{campo: Sum(campo) for campo in CAMPOS_JOGADOR_SOMA})
    )
    return {(str(linha["match_id"]), linha["team"]): linha for linha in linhas}


def aggregate_standings(matches, adjustments=None) -> list[TeamStanding]:
    """
    Agrega uma lista de `catalog.Match` (já filtrada para só as `finished`
    pelo chamador) numa tabela de classificação. Uma partida com placar
    ausente/inválido é ignorada inteira (nem conta como jogo disputado) —
    evita contaminar as somas.

    `adjustments`: iterável opcional de `StandingsAdjustment` já filtrado
    para a competição/temporada em questão — cada um soma `points_delta`
    aos pontos do time correspondente (ver nota 1 na docstring do módulo).
    """
    matches = list(matches)
    stats_por_lado = sum_player_stats_by_match_side([m.id for m in matches])

    tabela: dict[str, TeamStanding] = {}

    def linha(team_id, team_name) -> TeamStanding:
        # `team_id` sempre normalizado para string (ou None) — `m.home_team_id`
        # devolve um `uuid.UUID`, e os `StandingsAdjustment.team_id` abaixo
        # também precisam bater exatamente nesse tipo pra comparação funcionar.
        team_id_str = str(team_id) if team_id else None
        chave = team_id_str or team_name
        if chave not in tabela:
            tabela[chave] = TeamStanding(team_id=team_id_str, team_name=team_name)
        return tabela[chave]

    for m in matches:
        home_score, away_score = decreed.standings_score(m)
        if home_score is None or away_score is None:
            continue

        casa = linha(m.home_team_id, m.home_team_name)
        fora = linha(m.away_team_id, m.away_team_name)

        casa.played += 1
        fora.played += 1
        casa.goals_for += home_score
        casa.goals_against += away_score
        fora.goals_for += away_score
        fora.goals_against += home_score

        if home_score > away_score:
            casa.wins += 1
            casa.points += 3
            fora.losses += 1
        elif home_score < away_score:
            fora.wins += 1
            fora.points += 3
            casa.losses += 1
        else:
            casa.draws += 1
            fora.draws += 1
            casa.points += 1
            fora.points += 1

        for campo, casa_val, fora_val in [
            ("xg", m.home_xg, m.away_xg),
            ("shots", m.home_shots, m.away_shots),
            ("shots_on_target", m.home_shots_on_target, m.away_shots_on_target),
            ("possession", m.home_possession, m.away_possession),
            ("corners", m.home_corners, m.away_corners),
            ("fouls", m.home_fouls, m.away_fouls),
            ("yellow_cards", m.home_yellow_cards, m.away_yellow_cards),
            ("red_cards", m.home_red_cards, m.away_red_cards),
            ("passes", m.home_passes, m.away_passes),
            ("pass_accuracy", m.home_pass_accuracy, m.away_pass_accuracy),
        ]:
            setattr(casa, campo, getattr(casa, campo) + _num(casa_val))
            setattr(fora, campo, getattr(fora, campo) + _num(fora_val))
        # xga (Expected Goals Against) é o xG do ADVERSÁRIO, não um campo próprio da partida.
        casa.xga += _num(m.away_xg)
        fora.xga += _num(m.home_xg)

        stats_casa = stats_por_lado.get((str(m.id), "home"))
        stats_fora = stats_por_lado.get((str(m.id), "away"))
        for campo in CAMPOS_JOGADOR_SOMA:
            if stats_casa:
                setattr(casa, campo, getattr(casa, campo) + (stats_casa[campo] or 0))
            if stats_fora:
                setattr(fora, campo, getattr(fora, campo) + (stats_fora[campo] or 0))

    # Resultados decretados (W.O.): contam em pontos, jogos, vitórias/derrotas e gols, mas NÃO nas médias por jogo (não foram disputados): ver `decreed.py`.
    sem_estatistica: dict[str, int] = {}
    for g in decreed.pseudo_matches(matches):
        casa, fora = linha(g.home_team_id, g.home_team_name), linha(g.away_team_id, g.away_team_name)
        casa.played += 1
        fora.played += 1
        casa.goals_for += g.home_score
        casa.goals_against += g.away_score
        fora.goals_for += g.away_score
        fora.goals_against += g.home_score
        if g.home_score > g.away_score:
            casa.wins += 1
            casa.points += 3
            fora.losses += 1
        elif g.home_score < g.away_score:
            fora.wins += 1
            fora.points += 3
            casa.losses += 1
        else:
            casa.draws += 1
            fora.draws += 1
            casa.points += 1
            fora.points += 1
        for t in (casa, fora):
            sem_estatistica[t.team_id or t.team_name] = sem_estatistica.get(t.team_id or t.team_name, 0) + 1

    for chave, standing in tabela.items():
        divisor = standing.played - sem_estatistica.get(chave, 0)
        if divisor > 0:
            for campo in CAMPOS_MEDIA:
                setattr(standing, campo, round(getattr(standing, campo) / divisor, 2))

    if adjustments:
        for adj in adjustments:
            chave = str(adj.team_id)
            alvo = next((s for s in tabela.values() if s.team_id == chave), None)
            if alvo:
                alvo.points += adj.points_delta

    return list(tabela.values())


def compute_h2h(team_a: str, team_b: str, matches) -> dict:
    """Pontos/saldo/gols só nos confrontos diretos entre dois times, dentro do conjunto de partidas dado (réplica de `computeH2H`)."""
    pontos = {team_a: 0, team_b: 0}
    saldo = {team_a: 0, team_b: 0}
    gols = {team_a: 0, team_b: 0}

    for m in matches:
        home_score, away_score = decreed.standings_score(m)
        if home_score is None or away_score is None:
            continue
        nomes = {m.home_team_name, m.away_team_name}
        if nomes != {team_a, team_b}:
            continue

        mandante, visitante = m.home_team_name, m.away_team_name
        gols[mandante] += home_score
        gols[visitante] += away_score
        saldo[mandante] += home_score - away_score
        saldo[visitante] += away_score - home_score

        if home_score > away_score:
            pontos[mandante] += 3
        elif home_score < away_score:
            pontos[visitante] += 3
        else:
            pontos[mandante] += 1
            pontos[visitante] += 1

    return {"pontos": pontos, "saldo": saldo, "gols": gols}


def sort_standings(standings: list[TeamStanding], matches, criterios: list[str] | None = None) -> list[TeamStanding]:
    """
    Ordena a tabela aplicando os critérios de desempate em sequência — o
    primeiro critério que diferencia dois times decide (réplica de
    `sortStandingsWithCriteria`/`compareByTiebreaker`). Empate em tudo cai
    para ordem alfabética.

    `criterios` vem de `format_config.tiebreak_criteria` (competição +
    override da temporada — ver `CompetitionStandingsView`/
    `CompetitionGroupStandingsView` em `views.py`), configurável por
    competição no admin (`RegrasTab.tsx`); `None`/lista vazia cai no
    `CRITERIOS_PADRAO` abaixo.
    """
    criterios = criterios or CRITERIOS_PADRAO
    h2h_cache: dict[tuple[str, str], dict] = {}

    def h2h(a: TeamStanding, b: TeamStanding) -> dict:
        chave = tuple(sorted([a.team_name, b.team_name]))
        if chave not in h2h_cache:
            h2h_cache[chave] = compute_h2h(a.team_name, b.team_name, matches)
        return h2h_cache[chave]

    def comparar(a: TeamStanding, b: TeamStanding) -> int:
        for criterio in criterios:
            if criterio == "points":
                diff = b.points - a.points
            elif criterio == "wins":
                diff = b.wins - a.wins
            elif criterio == "goal_diff":
                diff = b.goal_diff - a.goal_diff
            elif criterio == "goals_for":
                diff = b.goals_for - a.goals_for
            elif criterio == "goals_against":
                diff = a.goals_against - b.goals_against
            elif criterio in ("h2h_points", "h2h_goal_diff", "h2h_goals_for"):
                dados = h2h(a, b)
                if criterio == "h2h_points":
                    diff = dados["pontos"][b.team_name] - dados["pontos"][a.team_name]
                elif criterio == "h2h_goal_diff":
                    diff = dados["saldo"][b.team_name] - dados["saldo"][a.team_name]
                else:
                    diff = dados["gols"][b.team_name] - dados["gols"][a.team_name]
            elif criterio in ("fewer_yellow_cards", "fewer_red_cards"):
                # `yellow_cards`/`red_cards` em `TeamStanding` são MÉDIA por
                # jogo (ver `CAMPOS_MEDIA_PARTIDA`, `aggregate_standings`),
                # não soma da temporada — comparar médias dá a MESMA ordem
                # que comparar somas quando os dois times têm o mesmo número
                # de jogos, o caso comum de um desempate (mesma
                # `competição`/`temporada`, calendário em dia). Times com
                # `played` bem diferente (jogos adiados) podem, em teoria,
                # inverter a ordem "correta" por soma — aceitável pelo mesmo
                # motivo já documentado para `compute_best_thirds`: critério
                # raro o bastante pra a perda de precisão não compensar
                # guardar totais à parte.
                campo = "yellow_cards" if criterio == "fewer_yellow_cards" else "red_cards"
                diff = getattr(a, campo) - getattr(b, campo)
            elif criterio == "draw":
                # "Sorteio" — último recurso previsto no regulamento de
                # muitas competições, quase nunca de fato necessário (os
                # critérios anteriores já resolvem a esmagadora maioria dos
                # empates). Não HÁ como o sistema simular um sorteio de
                # verdade de forma determinística; incluído na lista só para
                # o admin poder DOCUMENTAR que esta competição prevê
                # sorteio como última etapa — na prática funciona como um
                # marcador (`diff = 0`, segue pro desempate alfabético final
                # abaixo, o mesmo que já acontece hoje se todo o resto
                # empatar).
                diff = 0
            else:
                diff = 0
            if diff != 0:
                return diff
        return -1 if a.team_name < b.team_name else (1 if a.team_name > b.team_name else 0)

    import functools

    return sorted(standings, key=functools.cmp_to_key(comparar))


def resolve_season_rules(rules, season_id: str | None) -> list:
    """
    Réplica de `resolveSeasonRules`: entre as `CompetitionRule` da
    competição, uma regra com `season` preenchida e igual à temporada em
    questão tem PRIORIDADE sobre a regra padrão (`season=None`) — mas essa
    substituição é feita "por família" (mesmo `rule_type`, e para regras de
    posição, mesma faixa `position_from`), não em bloco — uma regra
    específica de temporada de um tipo não apaga as regras padrão de outro
    tipo que não foram sobrescritas.
    """
    especificas = [r for r in rules if season_id and str(r.season_id) == str(season_id)]
    padrao = [r for r in rules if r.season_id is None]

    def familia(r):
        return (r.rule_type, r.position_from, r.position_to) if r.rule_type != "cup_winner" else (r.rule_type, str(r.source_competition_id))

    familias_especificas = {familia(r) for r in especificas}
    return especificas + [r for r in padrao if familia(r) not in familias_especificas]


def assign_zones(standings: list[TeamStanding], rules, champions) -> None:
    """
    Preenche `zone_color`/`zone_description` de cada `TeamStanding` em
    lugar (não devolve nada), a partir das `CompetitionRule` da competição.

    Duas famílias de regra, resolvidas em ordem (réplica de
    `StandingsTable.tsx`): primeiro `cup_winner` (o time que for campeão
    declarado — via `CompetitionChampion` — da `source_competition` da
    regra ganha a zona, INDEPENDENTE da posição na tabela, e sai do fluxo
    normal); depois as regras de faixa de posição, andando posição a
    posição e pulando quem já ganhou zona pela regra de campeão (pra não
    contar a vaga duas vezes).
    """
    campeoes_por_competicao: dict[str, str] = {}
    for c in champions:
        # `champions` já vem ordenado do mais recente para o mais antigo
        # (ver `views.py`) — a primeira ocorrência de cada competição é o
        # campeão MAIS RECENTE, que é o que importa aqui.
        campeoes_por_competicao.setdefault(str(c.competition_id), c.team_name)

    regras_campeao = [r for r in rules if r.rule_type == "cup_winner"]
    regras_posicao = sorted(
        [r for r in rules if r.rule_type != "cup_winner"],
        key=lambda r: r.position_from or 0,
    )

    resolvidos_por_campeao: set[str] = set()
    for regra in regras_campeao:
        campeao = campeoes_por_competicao.get(str(regra.source_competition_id))
        if not campeao:
            continue
        alvo = next((s for s in standings if s.team_name == campeao), None)
        if alvo:
            alvo.zone_color = regra.color
            alvo.zone_description = regra.description
            resolvidos_por_campeao.add(alvo.team_name)

    posicao = 0
    for standing in standings:
        if standing.team_name in resolvidos_por_campeao:
            continue
        posicao += 1
        regra = next(
            (r for r in regras_posicao if r.position_from and r.position_from <= posicao <= (r.position_to or posicao)),
            None,
        )
        if regra:
            standing.zone_color = regra.color
            standing.zone_description = regra.description


@dataclass
class GroupStandings:
    """Classificação de UM grupo de uma fase de grupos — réplica de `GroupStandings` (`matchService.ts`)."""

    name: str
    standings: list[TeamStanding]


def compute_group_standings(matches, tiebreak_criteria: list[str] | None = None) -> list[GroupStandings]:
    """
    Agrupa `matches` (de UMA competição/temporada) por `Match.group_name`,
    calculando a classificação de cada grupo separadamente — réplica de
    `aggregateGroupStandings`. Partidas sem `group_name` são ignoradas (a
    competição não tem fase de grupos, ou estas partidas já são do
    mata-mata). Times que ainda não jogaram nenhuma partida finalizada no
    grupo aparecem mesmo assim, com a linha zerada — a tabela do grupo já
    existe desde a rodada 1, não só quando o primeiro resultado sai.
    """
    grupos: dict[str, list] = {}
    for m in matches:
        if not m.group_name:
            continue
        grupos.setdefault(m.group_name, []).append(m)

    resultado = []
    for nome, partidas_grupo in grupos.items():
        finalizadas = [m for m in partidas_grupo if m.status == "finished"]
        tabela = aggregate_standings(finalizadas)
        times_ja_na_tabela = {s.team_name for s in tabela}

        for m in partidas_grupo:
            for team_id, team_name in [(m.home_team_id, m.home_team_name), (m.away_team_id, m.away_team_name)]:
                if team_name not in times_ja_na_tabela:
                    tabela.append(TeamStanding(team_id=str(team_id) if team_id else None, team_name=team_name))
                    times_ja_na_tabela.add(team_name)

        tabela = sort_standings(tabela, finalizadas + decreed.pseudo_matches(finalizadas), tiebreak_criteria)   # o W.O. também vale nos confrontos diretos
        resultado.append(GroupStandings(name=nome, standings=tabela))

    resultado.sort(key=lambda g: g.name)
    return resultado


#: Critérios padrão pra desempatar melhores terceiros entre grupos diferentes
#: — réplica do fallback de `computeBestThirds` no original, exceto
#: `fair_play` (o schema novo guarda cartões como MÉDIA por jogo, não soma,
#: então não dá pra reaproveitar o mesmo cálculo sem distorcer — critério de
#: desempate raro o suficiente pra ser uma perda aceitável).
CRITERIOS_PADRAO_MELHORES_TERCEIROS = ["points", "goal_diff", "goals_for"]


def compute_best_thirds(groups: list[GroupStandings], count: int, tiebreak_criteria: list[str] | None = None) -> list[TeamStanding]:
    """
    Os melhores 3º-colocados entre todos os grupos (só considera grupos com
    3+ times) — réplica de `computeBestThirds`. `matches=[]` na chamada de
    `sort_standings` é seguro mesmo se `tiebreak_criteria` pedir um critério
    `h2h_*`: times de grupos diferentes nunca se enfrentaram, então o
    confronto direto sempre dá 0 e o desempate simplesmente passa para o
    próximo critério da lista.
    """
    terceiros = [g.standings[2] for g in groups if len(g.standings) >= 3]
    ordenados = sort_standings(terceiros, [], tiebreak_criteria or CRITERIOS_PADRAO_MELHORES_TERCEIROS)
    return ordenados[:count]


@dataclass
class TopScorer:
    player_name: str
    team_name: str
    goals: int = 0
    assists: int = 0

    @property
    def participacoes(self) -> int:
        return self.goals + self.assists


def get_top_scorers(events, limit: int = 30) -> list[TopScorer]:
    """
    Ranking de artilheiros a partir de `MatchEvent` — réplica de
    `getTopScorers()`. Conta gols normais E pênaltis convertidos (o projeto
    original documenta que esquecer pênaltis subestimava o artilheiro);
    gol contra nunca conta para quem marcou. Toda assistência registrada
    (`assist_player_name`) soma para o assistente, mesmo em eventos que não
    são gol de bola parada.
    """
    tabela: dict[tuple[str, str], TopScorer] = {}

    def linha(nome: str, time: str) -> TopScorer:
        chave = (nome, time)
        if chave not in tabela:
            tabela[chave] = TopScorer(player_name=nome, team_name=time)
        return tabela[chave]

    for e in events:
        time_nome = e.match.home_team_name if e.team == "home" else e.match.away_team_name
        if e.type in ("goal", "penalty"):
            linha(e.player_name, time_nome).goals += 1
        if e.assist_player_name:
            linha(e.assist_player_name, time_nome).assists += 1

    ranking = sorted(tabela.values(), key=lambda s: (-s.goals, -s.assists))
    return ranking[:limit]


def get_top_scorers_db(matches, limit: int = 30) -> list[TopScorer]:
    """Mesmo resultado de `get_top_scorers`, mas agregado no banco (2 consultas pequenas
    em vez de baixar todos os eventos da competição)."""
    from django.db.models import Case, Count, F, When
    from .models import MatchEvent

    eventos = MatchEvent.objects.filter(match__in=matches).annotate(
        time_nome=Case(When(team="home", then=F("match__home_team_name")), default=F("match__away_team_name")),
    )
    tabela: dict[tuple[str, str], TopScorer] = {}

    def linha(nome: str, time: str) -> TopScorer:
        return tabela.setdefault((nome, time), TopScorer(player_name=nome, team_name=time))

    for row in eventos.filter(type__in=("goal", "penalty")).values("player_name", "time_nome").annotate(n=Count("id")):
        linha(row["player_name"], row["time_nome"]).goals += row["n"]
    for row in eventos.exclude(assist_player_name__isnull=True).exclude(assist_player_name="").values("assist_player_name", "time_nome").annotate(n=Count("id")):
        linha(row["assist_player_name"], row["time_nome"]).assists += row["n"]
    ranking = sorted(tabela.values(), key=lambda s: (-s.goals, -s.assists, s.player_name))
    return ranking[:limit]


@dataclass
class TeamInsight:
    resumo: str
    tendencia: str  # "subindo" | "estavel" | "caindo"
    pontos_fortes: list[str] = field(default_factory=list)
    fragilidades: list[str] = field(default_factory=list)
    gerado_em: date = field(default_factory=date.today)


def generate_team_insight(standing: TeamStanding) -> TeamInsight:
    """
    "Leitura automática" de um time a partir da sua linha na tabela —
    heurística de limiares fixos, NÃO é machine learning nem usa o motor de
    previsão (`apps.predictions`) — réplica de `generateTeamInsightFromStats`,
    com a correção descrita na nota 2 da docstring do módulo: como `xg`/`xga`
    aqui já são média por jogo (ver `CAMPOS_MEDIA`), todas as comparações
    são feitas em "por jogo", nunca misturando um total de temporada com
    uma média.
    """
    jogos = max(standing.played, 1)
    gols_pro_por_jogo = standing.goals_for / jogos
    gols_contra_por_jogo = standing.goals_against / jogos
    taxa_vitoria = standing.wins / jogos

    eficiencia_ofensiva = (gols_pro_por_jogo / standing.xg) if standing.xg > 0 else 1.0
    eficiencia_defensiva = (gols_contra_por_jogo / standing.xga) if standing.xga > 0 else 1.0
    precisao_finalizacao = (standing.shots_on_target / standing.shots) if standing.shots > 0 else 0.0

    fortes, fracos = [], []

    if taxa_vitoria >= 0.6:
        fortes.append("Alta taxa de vitórias")
    if eficiencia_ofensiva > 1.1:
        fortes.append("Eficiência acima do esperado (supera o xG)")
    if eficiencia_defensiva < 0.9:
        fortes.append("Defesa sólida — concede menos do que o esperado")
    if standing.possession > 55:
        fortes.append(f"Controle de bola dominante ({standing.possession:.0f}% de posse)")
    if precisao_finalizacao > 0.45:
        fortes.append("Alta precisão de finalização")

    if taxa_vitoria < 0.35:
        fracos.append("Baixa taxa de vitórias")
    if eficiencia_ofensiva < 0.85:
        fracos.append("Eficiência ofensiva abaixo do esperado (fica aquém do xG)")
    if eficiencia_defensiva > 1.15:
        fracos.append("Defesa vulnerável — concede mais do que o esperado")
    if standing.possession and standing.possession < 45:
        fracos.append("Pouco controle de bola")
    if standing.shots > 0 and precisao_finalizacao < 0.3:
        fracos.append("Baixa precisão de finalização")

    pontos_por_jogo = standing.points / jogos
    if pontos_por_jogo > 2:
        tendencia = "subindo"
    elif pontos_por_jogo > 1.2:
        tendencia = "estavel"
    else:
        tendencia = "caindo"

    sinal = "+" if standing.goal_diff >= 0 else ""
    diff_xg = standing.xg - standing.xga
    resumo = (
        f"{standing.team_name} tem {standing.wins}V {standing.draws}E {standing.losses}D em {standing.played} "
        f"jogos, com saldo de gols {sinal}{standing.goal_diff} e xG diferencial de {diff_xg:+.1f} por jogo."
    )
    if fortes:
        resumo += f" Ponto forte: {fortes[0]}."

    return TeamInsight(resumo=resumo, tendencia=tendencia, pontos_fortes=fortes, fragilidades=fracos)


# ─── Conversão dataclass → dict, para servir aos serializers do DRF ────────
# `dataclasses.asdict` não inclui `@property` (goal_diff, participacoes) —
# esses dois helpers completam o dict manualmente antes de entregar à view.

def standing_to_dict(standing: TeamStanding) -> dict:
    d = dataclasses.asdict(standing)
    d["goal_diff"] = standing.goal_diff
    return d


def top_scorer_to_dict(scorer: TopScorer) -> dict:
    d = dataclasses.asdict(scorer)
    d["participacoes"] = scorer.participacoes
    return d
