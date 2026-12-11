"""
Motor de previsão estatístico — tradução DIRETA e FIEL dos módulos
`src/prediction-engine/{team-strength,goal-model,market-generators}.ts` do
projeto original (TypeScript) para Python. Mesmas fórmulas, mesma ordem de
operações, comentários explicando o raciocínio estatístico por trás de cada
uma.

Visão geral do pipeline (cada etapa alimenta a próxima):

1. **Força dos times** (`calculate_team_strength`): a partir de estatísticas
   agregadas de partidas recentes de um time, calcula um "índice de força"
   ofensiva e defensiva, normalizado contra a média da liga (1.0 = média).
2. **Gols esperados / λ (lambda)** (`calculate_lambdas`): combina a força
   ofensiva de um time com a fragilidade defensiva do adversário para
   estimar quantos gols cada time deve marcar nesta partida especificamente.
3. **Matriz de placares** (`build_score_matrix`): usando os λ acima e a
   distribuição de Poisson (o modelo estatístico padrão para "número de
   eventos raros e independentes num intervalo", como gols num jogo de
   futebol), calcula a probabilidade de CADA placar exato possível
   (0x0, 1x0, 0x1, 1x1, 2x0, ...).
4. **Geração de mercados** (`generate_all_markets`): soma fatias dessa
   matriz de placares (e outras distribuições de Poisson para escanteios/
   cartões/finalizações) para responder a cada pergunta de aposta
   específica ("qual a chance do total de gols ser mais que 2.5?", "qual a
   chance de ambos marcarem?", etc.).

Por que Poisson para gols? Cada gol, tomado isoladamente, é um evento raro
(poucos por jogo) que pode acontecer a qualquer momento dos 90 minutos, e a
ocorrência de um gol não torna o próximo mais ou menos provável de forma
determinística (aproximação razoável, mesmo sabendo que na vida real times
que sofrem gol às vezes se lançam mais ao ataque). Essas são exatamente as
condições em que a distribuição de Poisson é o modelo padrão da literatura
de modelagem esportiva (o "modelo de Poisson para futebol" é uma técnica
consagrada, usada por praticamente toda casa de apostas como ponto de
partida).
"""

import math
from dataclasses import dataclass, field
from decimal import Decimal

from apps.calculators.formulas import probabilidade_para_odd_justa

# ═══════════════════════════════════════════════════════════════════════════
# Constantes — linhas de mercado e limites do modelo
# ═══════════════════════════════════════════════════════════════════════════

#: Número máximo de gols considerados por time na matriz de placares. Acima
#: disso, a probabilidade já é tão próxima de zero que não compensa o custo
#: computacional de calcular (uma matriz maior é O(n²) mais cara).
MAX_GOALS = 10
TOP_SCORES_TO_SHOW = 12

TOTAL_GOALS_LINES = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]
TEAM_GOALS_LINES = [0.5, 1.5, 2.5, 3.5]
HANDICAP_LINES = [-2.0, -1.5, -1.0, -0.5, 0.5, 1.0, 1.5, 2.0]
CORNERS_LINES = [7.5, 8.5, 9.5, 10.5, 11.5]
CARDS_LINES = [0.5, 1.5, 2.5, 3.5, 4.5, 5.5]
TEAM_CARDS_LINES = [0.5, 1.5, 2.5, 3.5]
SHOTS_LINES = [8.5, 10.5, 12.5, 14.5]
SHOTS_ON_TARGET_LINES = [3.5, 4.5, 5.5, 6.5]
HALF_GOALS_LINES = [0.5, 1.5, 2.5]
TEAM_CORNERS_LINES = [3.5, 4.5, 5.5, 6.5]
HALF_CORNERS_LINES = [3.5, 4.5, 5.5]
GK_SAVES_LINES = [3.5, 4.5, 5.5, 6.5, 7.5]
BIG_SAVES_LINES = [0.5, 1.5, 2.5, 3.5]
FOULS_LINES = [18.5, 21.5, 24.5, 27.5]
PASSES_LINES = [350, 400, 450, 500]
GOAL_RANGES = [("0-1 gols", 0, 1), ("2-3 gols", 2, 3), ("4-5 gols", 4, 5), ("6+", 6, math.inf)]

#: Os 8 pesos ajustáveis do modelo (ver `PredictionSettings` em models.py),
#: na ordem usada pelo painel admin — fonte única para não haver divergência
#: entre "quais campos contam como peso" em diferentes pontos do código.
WEIGHT_FIELDS = [
    "weight_xg", "weight_goals", "weight_recent_form", "weight_home_advantage",
    "weight_head_to_head", "weight_defense", "weight_possession", "weight_shots",
]


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _clamp01(v: float) -> float:
    return _clamp(v, 0.0, 1.0)


def _safe_div(a: float, b: float) -> float:
    """Divisão que devolve 1.0 (neutro) em vez de lançar erro quando `b` é zero — evita checagem de zero espalhada por todo o código de força de time."""
    if not b:
        return 1.0
    return a / b


# ═══════════════════════════════════════════════════════════════════════════
# Etapa 1 — Força do time
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class TeamAggregatedStats:
    """
    Estatísticas agregadas de um time ao longo de várias partidas recentes —
    a ENTRADA de `calculate_team_strength`. Quem produz este objeto (somando
    as linhas de `apps.catalog.Match`/`apps.catalog.PlayerMatchStat` das
    últimas N partidas do time) é uma etapa de coleta separada, equivalente
    a `src/prediction-engine/data-collector.ts` no projeto original — um
    pipeline de agregação que fica como próxima extensão natural deste app
    (hoje os endpoints de cálculo aceitam essas estatísticas já agregadas,
    calculadas manualmente ou por um script/consulta separada).
    """

    team_name: str = ""
    matches_played: int = 0
    goals_scored: float = 0
    goals_conceded: float = 0
    xg_total: float = 0
    xga_total: float = 0
    shots_total: float = 0
    shots_on_target_total: float = 0
    big_chances_total: float = 0
    big_chances_scored_total: float = 0
    big_saves_total: float = 0
    gk_saves_total: float = 0
    passes_total: float = 0
    corners_for: float = 0
    corners_against: float = 0
    fouls_total: float = 0
    yellow_cards_total: float = 0
    clean_sheets: float = 0
    first_half_goals_scored: float = 0
    first_half_goals_conceded: float = 0
    second_half_goals_scored: float = 0
    second_half_goals_conceded: float = 0
    possession_avg: float = 0
    #: Últimos resultados, mais recente primeiro ("W"/"D"/"L").
    recent_form: list[str] = field(default_factory=list)
    #: xG ponderado por decaimento temporal (peso maior para jogos mais
    #: recentes) — soma de `xg_do_jogo_i * decay^i`, já calculada por quem
    #: monta este objeto (o decaimento em si é aplicado na coleta).
    weighted_xg: float = 0
    weighted_xga: float = 0
    #: Regra "v0c-xg" (ver `collector.REGRA_ENV`): False = o time NÃO tem nenhum jogo com esse dado na amostra, e o motor desliga o componente
    #: e redistribui o peso. O padrão (True) reproduz exatamente o v0 de sempre: quem monta o objeto sem a regra nunca mexe nestes campos.
    xg_available: bool = True
    shots_available: bool = True
    possession_available: bool = True


@dataclass
class LeagueAverages:
    goals_per_game: float = 2.7
    xg_per_game: float = 2.7
    shots_per_game: float = 24.0
    #: Regra "v0c-xg": False = a liga não tem nenhum jogo com xG (ou finalizações) na amostra. Padrão True = v0 de sempre.
    xg_available: bool = True
    shots_available: bool = True


@dataclass
class PredictionSettingsData:
    """Espelha `models.PredictionSettings` como um objeto simples, para o motor não depender do Django ORM."""

    weight_xg: float = 30
    weight_goals: float = 25
    weight_recent_form: float = 15
    weight_home_advantage: float = 10
    weight_head_to_head: float = 10
    weight_defense: float = 5
    weight_possession: float = 3
    weight_shots: float = 2
    decay_factor: float = 0.90
    home_advantage_factor: float = 1.25


@dataclass
class NormalizedWeights:
    xg: float
    goals: float
    recent_form: float
    home_advantage: float
    possession: float
    shots: float
    defense: float
    head_to_head: float


def normalize_weights(settings: PredictionSettingsData) -> NormalizedWeights:
    """
    Normaliza os pesos brutos (cada um de 0 a 100, configurados no admin)
    para as frações que o motor de fato usa.

    Os 6 pesos de ATAQUE (`xg`, `goals`, `recent_form`, `home_advantage`,
    `possession`, `shots`) são normalizados ENTRE SI, de modo que a soma
    deles dê 1.0 — são os únicos que entram na soma ponderada de
    `calculate_team_strength` abaixo. `defense` e `head_to_head` vivem em
    fórmulas totalmente separadas (`defense` no blend de força defensiva
    logo abaixo; `head_to_head` — confronto direto — não é usado neste
    módulo, é aplicado como um multiplicador à parte em outra etapa do
    motor), então cada um recebe seu PRÓPRIO dial independente (0-100 →
    0.0-1.0), sem competir pela mesma "massa" de peso dos 6 de ataque.
    """
    attack_total = (
        settings.weight_xg + settings.weight_goals + settings.weight_recent_form
        + settings.weight_home_advantage + settings.weight_possession + settings.weight_shots
    )
    attack_div = attack_total if attack_total > 0 else 1

    return NormalizedWeights(
        xg=settings.weight_xg / attack_div,
        goals=settings.weight_goals / attack_div,
        recent_form=settings.weight_recent_form / attack_div,
        home_advantage=settings.weight_home_advantage / attack_div,
        possession=settings.weight_possession / attack_div,
        shots=settings.weight_shots / attack_div,
        defense=_clamp01(settings.weight_defense / 100),
        head_to_head=_clamp01(settings.weight_head_to_head / 100),
    )


@dataclass
class TeamStrength:
    """Saída de `calculate_team_strength` — os índices que alimentam o cálculo de λ (gols esperados) na Etapa 2."""

    team_name: str
    attack_strength: float
    defense_strength: float
    overall_strength: float
    # Métricas "por jogo" repassadas para os geradores de mercado (escanteios, cartões etc. usam a média bruta, não os índices normalizados).
    goals_per_game: float = 0
    goals_conceded_per_game: float = 0
    shots_per_game: float = 0
    shots_on_target_per_game: float = 0
    corners_per_game: float = 0
    yellow_cards_per_game: float = 0
    gk_saves_per_game: float = 0
    big_saves_per_game: float = 0
    fouls_per_game: float = 0
    passes_per_game: float = 0
    first_half_corners_per_game: float = 0
    second_half_corners_per_game: float = 0
    first_half_goals_per_game: float = 0.5
    first_half_conceded_per_game: float = 0.5
    second_half_goals_per_game: float = 0.5
    second_half_conceded_per_game: float = 0.5


def calculate_team_strength(
    stats: TeamAggregatedStats,
    context_stats: TeamAggregatedStats,
    league_avg: LeagueAverages,
    settings: PredictionSettingsData,
) -> TeamStrength:
    """
    Calcula a força ofensiva e defensiva de um time, normalizada contra a
    média da liga (1.0 = exatamente na média; 1.3 = 30% acima da média;
    0.7 = 30% abaixo).

    `stats` são as estatísticas GERAIS do time (todos os jogos recentes);
    `context_stats` são as estatísticas só de jogos EM CASA (se estamos
    calculando a força do mandante) ou só FORA (se é o visitante) — usadas
    para o fator de "vantagem de mando" dentro da força ofensiva.
    """
    mp = stats.matches_played or 1
    cmp_ = context_stats.matches_played or 1
    w = normalize_weights(settings)

    goals_per_game = stats.goals_scored / mp
    goals_conceded_per_game = stats.goals_conceded / mp
    xg_per_game = stats.xg_total / mp
    xga_per_game = stats.xga_total / mp
    shots_per_game = stats.shots_total / mp
    shots_on_target_per_game = stats.shots_on_target_total / mp
    big_chances_per_game = stats.big_chances_total / mp
    big_chances_scored_per_game = stats.big_chances_scored_total / mp
    big_saves_per_game = stats.big_saves_total / mp
    gk_saves_per_game = stats.gk_saves_total / mp
    passes_per_game = stats.passes_total / mp
    corners_per_game = stats.corners_for / mp
    fouls_per_game = stats.fouls_total / mp
    yellow_cards_per_game = stats.yellow_cards_total / mp
    first_half_goals_per_game = stats.first_half_goals_scored / mp
    first_half_conceded_per_game = stats.first_half_goals_conceded / mp
    second_half_goals_per_game = stats.second_half_goals_scored / mp
    second_half_conceded_per_game = stats.second_half_goals_conceded / mp

    form_points = _compute_form_points(stats.recent_form)

    # ── Força ofensiva ──
    # Média por TIME (não por jogo, que soma os dois times) — por isso ÷ 2.
    lg_goals = (league_avg.goals_per_game / 2) or 1.35
    lg_xg = (league_avg.xg_per_game / 2) or 1.35
    lg_shots = (league_avg.shots_per_game / 2) or 12

    goals_factor = _safe_div(goals_per_game, lg_goals)
    shots_factor = _safe_div(shots_per_game, lg_shots)

    # Regra "v0c-xg" (só muda algo se o coletor marcou algum dado como indisponível; com os padrões True nada abaixo se aplica).
    usar_xg = stats.xg_available and league_avg.xg_available
    usar_chutes = stats.shots_available and league_avg.shots_available
    usar_posse = stats.possession_available

    context_goals_per_game = context_stats.goals_scored / cmp_
    context_xg_per_game = context_stats.xg_total / cmp_
    if usar_xg and context_stats.xg_available:
        context_factor = _safe_div((context_goals_per_game + context_xg_per_game) / 2, lg_goals)
    else:
        context_factor = _safe_div(context_goals_per_game, lg_goals)       # sem xG no contexto: só gols (como o v0c B1)

    weighted_sum = sum(settings.decay_factor**i for i in range(stats.matches_played)) or 1
    weighted_xg_per_game = (stats.weighted_xg / weighted_sum) if stats.matches_played > 0 else xg_per_game
    weighted_xg_factor = _safe_div(weighted_xg_per_game, lg_xg)

    w_xg, w_shots, w_poss = w.xg, w.shots, w.possession
    w_goals, w_form, w_home = w.goals, w.recent_form, w.home_advantage
    if not (usar_xg and usar_chutes and usar_posse):
        # Componente sem nenhum dado: peso 0 e os demais pesos de ataque são divididos pela soma que sobrou (soma de novo = 1),
        # igual ao `v0c.forca` (B1). Nunca entra zero no lugar do dado.
        if not usar_xg:
            w_xg = 0.0
        if not usar_chutes:
            w_shots = 0.0
        if not usar_posse:
            w_poss = 0.0
        resto = (w_xg + w_goals + w_shots + w_form + w_home + w_poss) or 1.0
        w_xg, w_goals, w_shots, w_form, w_home, w_poss = (v / resto for v in (w_xg, w_goals, w_shots, w_form, w_home, w_poss))

    attack_strength = (
        w_xg * weighted_xg_factor
        + w_goals * goals_factor
        + w_shots * shots_factor
        + w_form * (form_points / 2.0)  # normaliza: máx 3.0 pontos → ~1.5
        + w_home * context_factor
        + w_poss * _safe_div(stats.possession_avg, 50)
    )

    # Modificador de eficiência: times muito clínicos convertendo grandes
    # chances em gol têm um pequeno bônus adicional (0.8 a 1.3x).
    big_chances_conversion = (
        min(big_chances_scored_per_game / big_chances_per_game, 1.0) if big_chances_per_game > 0 else 0
    )
    efficiency_multiplier = (0.8 + big_chances_conversion * 0.5) if big_chances_per_game > 0 else 1.0
    final_attack_strength = attack_strength * efficiency_multiplier

    # ── Força defensiva ──
    # Quanto MENOS gols sofridos, MAIOR o fator (por isso o cálculo é
    # invertido: média_da_liga / gols_sofridos, não o contrário).
    lg_goals_conceded = lg_goals
    lg_xga = lg_xg
    DEFENSE_EPSILON = 0.05  # evita divisão por (quase) zero num shutout isolado
    MAX_DEFENSE_FACTOR = 3.0  # teto para uma amostra pequena não inflar demais o índice

    if stats.matches_played == 0:
        goals_conceded_factor = 1.0
        xga_conceded_factor = 1.0
        weighted_xga_factor = 1.0
    else:
        goals_conceded_factor = min(_safe_div(lg_goals_conceded, max(goals_conceded_per_game, DEFENSE_EPSILON)), MAX_DEFENSE_FACTOR)
        xga_conceded_factor = min(_safe_div(lg_xga, max(xga_per_game, DEFENSE_EPSILON)), MAX_DEFENSE_FACTOR)
        weighted_xga_per_game = stats.weighted_xga / weighted_sum
        weighted_xga_factor = min(_safe_div(lg_xga, max(weighted_xga_per_game, DEFENSE_EPSILON)), MAX_DEFENSE_FACTOR)

    if usar_xg:
        defense_base = (goals_conceded_factor + xga_conceded_factor + weighted_xga_factor) / 3
    else:
        # Sem xG: a defesa usa só o fator de gols sofridos e o modificador de goleiro (que depende do xGA) fica neutro (1,0).
        defense_base = goals_conceded_factor
        xga_per_game = 0.0
    defense_strength = w.defense * defense_base + (1 - w.defense) * 1.0

    # Goleiros que fazem muitas grandes defesas relativas ao xG sofrido
    # ganham um pequeno bônus de até +10% na força defensiva.
    save_modifier = (1.0 + (big_saves_per_game / (xga_per_game * 2)) * 0.1) if xga_per_game > 0 else 1.0
    final_defense_strength = defense_strength * save_modifier

    overall_strength = final_attack_strength * 0.55 + final_defense_strength * 0.45

    return TeamStrength(
        team_name=stats.team_name,
        attack_strength=final_attack_strength,
        defense_strength=final_defense_strength,
        overall_strength=overall_strength,
        goals_per_game=goals_per_game,
        goals_conceded_per_game=goals_conceded_per_game,
        shots_per_game=shots_per_game,
        shots_on_target_per_game=shots_on_target_per_game,
        corners_per_game=corners_per_game,
        yellow_cards_per_game=yellow_cards_per_game,
        gk_saves_per_game=gk_saves_per_game,
        big_saves_per_game=big_saves_per_game,
        fouls_per_game=fouls_per_game,
        passes_per_game=passes_per_game,
        first_half_corners_per_game=corners_per_game * 0.45,
        second_half_corners_per_game=corners_per_game * 0.55,
        first_half_goals_per_game=first_half_goals_per_game,
        first_half_conceded_per_game=first_half_conceded_per_game,
        second_half_goals_per_game=second_half_goals_per_game,
        second_half_conceded_per_game=second_half_conceded_per_game,
    )


def _compute_form_points(form: list[str]) -> float:
    """Média de pontos por jogo na forma recente (V=3, E=1, D=0) — 1.0 (neutro) se não há histórico."""
    if not form:
        return 1.0
    pontos = {"W": 3, "D": 1, "L": 0}
    valores = [pontos.get(r, 0) for r in form]
    return sum(valores) / len(valores)


# ═══════════════════════════════════════════════════════════════════════════
# Etapa 2 e 3 — Distribuição de Poisson, gols esperados (λ) e matriz de placares
# ═══════════════════════════════════════════════════════════════════════════

def poisson_pmf(lam: float, k: int) -> float:
    """
    Função de massa de probabilidade de Poisson: P(X = k) para uma taxa
    esperada `lambda` (λ).

    Fórmula: P(X=k) = e^(−λ) · λᵏ / k!

    Calculada em espaço logarítmico (`log P = −λ + k·ln(λ) − ln(k!)`, depois
    `exp()`) em vez de multiplicar `λ**k` e dividir por `k!` diretamente —
    para λ e k moderados, `λ**k` e `k!` crescem rápido demais e estourariam
    a precisão de ponto flutuante antes mesmo da divisão acontecer; somar
    logaritmos evita esse problema numérico.
    """
    if lam <= 0:
        return 1.0 if k == 0 else 0.0
    log_p = -lam + k * math.log(lam) - math.lgamma(k + 1)
    return math.exp(log_p)


def poisson_cdf(lam: float, k: int) -> float:
    """Poisson acumulada: P(X <= k) — soma da PMF de 0 até k."""
    total = sum(poisson_pmf(lam, i) for i in range(k + 1))
    return min(total, 1.0)


@dataclass
class ScoreMatrix:
    matrix: list[list[float]]
    max_goals: int
    lambda_home: float
    lambda_away: float


def build_score_matrix(lambda_home: float, lambda_away: float, max_goals: int = MAX_GOALS) -> ScoreMatrix:
    """
    Constrói uma matriz (max_goals+1) × (max_goals+1) de probabilidades de
    placar exato, assumindo que os gols do mandante e do visitante são
    variáveis de Poisson INDEPENDENTES:

        matrix[h][a] = P(mandante marca h) × P(visitante marca a)

    "Independentes" é uma simplificação real do modelo (na prática, o
    placar de um afeta um pouco a postura tática do outro) — aceita porque
    o ganho de precisão de modelar a dependência é pequeno perto da
    complexidade que adicionaria, e é a mesma simplificação amplamente usada
    na literatura ("modelo de Poisson independente" de Maher, 1982).
    """
    matrix = [
        [poisson_pmf(lambda_home, h) * poisson_pmf(lambda_away, a) for a in range(max_goals + 1)]
        for h in range(max_goals + 1)
    ]
    return ScoreMatrix(matrix=matrix, max_goals=max_goals, lambda_home=lambda_home, lambda_away=lambda_away)


def calculate_lambdas(
    home: TeamStrength, away: TeamStrength, league_avg: LeagueAverages, home_advantage_factor: float,
) -> tuple[float, float]:
    """
    Estima os gols esperados (λ) de cada time NESTA partida específica,
    combinando o ataque de um time com a fragilidade defensiva do outro:

        λ_mandante = ataque_mandante × fragilidade_defensiva_visitante × média_gols_por_time × fator_mando
        λ_visitante = ataque_visitante × fragilidade_defensiva_mandante × média_gols_por_time

    onde `fragilidade_defensiva = 1 / força_defensiva` (uma defesa forte
    — índice alto — produz uma fragilidade baixa, reduzindo o λ do
    ataque adversário). O `fator_mando` (> 1.0) empurra só o λ do
    mandante para cima, modelando a vantagem estatisticamente observada
    de jogar em casa (torcida, ausência de deslocamento, familiaridade com
    o gramado).

    Os dois `clamp` finais existem para blindar o modelo contra jogos
    extremos (um time em fragilidade defensiva catastrófica multiplicada
    por um ataque muito acima da média poderia gerar λ > 10, o que geraria
    probabilidades irreais de placares elásticos como 8x0).
    """
    avg_goals_per_team = (league_avg.goals_per_game or 2.7) / 2

    away_def_weakness = _clamp(_safe_div(1, away.defense_strength or 1), 0.3, 3.0)
    home_def_weakness = _clamp(_safe_div(1, home.defense_strength or 1), 0.3, 3.0)

    lambda_home = home.attack_strength * away_def_weakness * avg_goals_per_team * home_advantage_factor
    lambda_away = away.attack_strength * home_def_weakness * avg_goals_per_team

    return _clamp(lambda_home, 0.2, 5.0), _clamp(lambda_away, 0.2, 5.0)


def calculate_half_time_lambdas(home: TeamStrength, away: TeamStrength, half: str) -> tuple[float, float]:
    """λ específicos para o 1º ou 2º tempo, usando a média de gols marcados naquele tempo (não uma fração fixa dos 90 min)."""
    if half == "first":
        return (_clamp(home.first_half_goals_per_game, 0.1, 3.0), _clamp(away.first_half_goals_per_game, 0.1, 3.0))
    return (_clamp(home.second_half_goals_per_game, 0.1, 3.0), _clamp(away.second_half_goals_per_game, 0.1, 3.0))


# ═══════════════════════════════════════════════════════════════════════════
# Etapa 4 — Geração de mercados
# ═══════════════════════════════════════════════════════════════════════════

@dataclass
class MarketOutcome:
    label: str
    probability: float
    fair_odd: Decimal


@dataclass
class MarketPrediction:
    id: str
    name: str
    category: str
    outcomes: list[MarketOutcome]


def _outcome(label: str, probability: float) -> MarketOutcome:
    p = _clamp01(probability)
    return MarketOutcome(label=label, probability=p, fair_odd=probabilidade_para_odd_justa(p))


def _home_win_prob(m: ScoreMatrix) -> float:
    return sum(m.matrix[h][a] for h in range(m.max_goals + 1) for a in range(h))


def _draw_prob(m: ScoreMatrix) -> float:
    return sum(m.matrix[i][i] for i in range(m.max_goals + 1))


def _away_win_prob(m: ScoreMatrix) -> float:
    return sum(m.matrix[h][a] for h in range(m.max_goals + 1) for a in range(h + 1, m.max_goals + 1))


def _total_goals_over_prob(m: ScoreMatrix, line: float) -> float:
    return sum(
        m.matrix[h][a]
        for h in range(m.max_goals + 1) for a in range(m.max_goals + 1)
        if h + a > line
    )


def _team_goals_over_prob(m: ScoreMatrix, side: str, line: float) -> float:
    total = 0.0
    for h in range(m.max_goals + 1):
        for a in range(m.max_goals + 1):
            goals = h if side == "home" else a
            if goals > line:
                total += m.matrix[h][a]
    return total


def _btts_prob(m: ScoreMatrix) -> float:
    return sum(m.matrix[h][a] for h in range(1, m.max_goals + 1) for a in range(1, m.max_goals + 1))


def generate_all_markets(
    score_matrix: ScoreMatrix, home: TeamStrength, away: TeamStrength, home_team: str, away_team: str,
) -> list[MarketPrediction]:
    """
    Gera TODOS os mercados suportados a partir da matriz de placares e dos
    índices de força dos dois times. Arquitetura deliberada: cada mercado é
    uma função independente — adicionar um mercado novo no futuro só exige
    escrever mais uma função e adicioná-la a esta lista, sem tocar em
    nenhuma das outras.
    """
    m = score_matrix
    markets = [
        _generate_1x2(m, home_team, away_team),
        _generate_chance_dupla(m, home_team, away_team),
        _generate_draw_no_bet(m, home_team, away_team),
        _generate_over_under_total(m),
        _generate_btts(m),
        _generate_exact_score(m),
        _generate_goal_range(m),
        _generate_first_half_1x2(home, away),
        _generate_second_half_1x2(home, away),
        _generate_first_half_ou(home, away),
        _generate_second_half_ou(home, away),
        _generate_first_goal_scorer(m, home_team, away_team),
        _generate_home_team_total(m, home_team),
        _generate_away_team_total(m, away_team),
        _generate_clean_sheet(m, home_team, away_team),
        _generate_team_to_score_2plus(m, home_team, away_team),
        _generate_team_to_score_3plus(m, home_team, away_team),
        _generate_asian_handicap(m),
        _generate_corners_ou(home.corners_per_game + away.corners_per_game),
        _generate_team_corners_ou(home, away, home_team, away_team),
        _generate_half_time_corners(home, away),
        _generate_cards_ou(home.yellow_cards_per_game + away.yellow_cards_per_game),
        _generate_team_cards(home, away, home_team, away_team),
        _generate_shots_ou(home, away),
        _generate_shots_on_target_ou(home, away),
        _generate_gk_saves_ou(home, away),
        _generate_big_saves_ou(home, away),
        _generate_fouls_ou(home, away),
    ]
    if home.passes_per_game > 0 or away.passes_per_game > 0:
        markets.append(_generate_passes_ou(home, away))
    markets.append(_generate_result_plus_over(m, home_team, away_team))
    markets.append(_generate_result_plus_btts(m, home_team, away_team))
    return markets


def _generate_1x2(m, home_team, away_team):
    return MarketPrediction("1x2", "Resultado Final", "resultado", [
        _outcome(f"Vitória {home_team}", _home_win_prob(m)),
        _outcome("Empate", _draw_prob(m)),
        _outcome(f"Vitória {away_team}", _away_win_prob(m)),
    ])


def _generate_chance_dupla(m, home_team, away_team):
    hw, d, aw = _home_win_prob(m), _draw_prob(m), _away_win_prob(m)
    return MarketPrediction("chance-dupla", "Chance Dupla", "resultado", [
        _outcome(f"{home_team} ou Empate (1X)", hw + d),
        _outcome(f"{home_team} ou {away_team} (12)", hw + aw),
        _outcome(f"{away_team} ou Empate (X2)", aw + d),
    ])


def _generate_draw_no_bet(m, home_team, away_team):
    hw, aw = _home_win_prob(m), _away_win_prob(m)
    total = hw + aw
    return MarketPrediction("draw-no-bet", "Empate Anula", "resultado", [
        _outcome(home_team, hw / total if total > 0 else 0.5),
        _outcome(away_team, aw / total if total > 0 else 0.5),
    ])


def _generate_over_under_total(m):
    outcomes = []
    for line in TOTAL_GOALS_LINES:
        over = _total_goals_over_prob(m, line)
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("over-under-total", "Over / Under (Total)", "gols", outcomes)


def _generate_btts(m):
    yes = _btts_prob(m)
    return MarketPrediction("btts", "Ambos Marcam", "gols", [_outcome("Sim", yes), _outcome("Não", 1 - yes)])


def _generate_exact_score(m):
    scores = []
    limite = min(m.max_goals, 6)
    for h in range(limite + 1):
        for a in range(limite + 1):
            scores.append((f"{h} x {a}", m.matrix[h][a]))
    scores.sort(key=lambda s: s[1], reverse=True)
    top = scores[:TOP_SCORES_TO_SHOW]
    return MarketPrediction("exact-score", "Placar Exato", "gols", [_outcome(label, p) for label, p in top])


def _generate_goal_range(m):
    outcomes = []
    for label, lo, hi in GOAL_RANGES:
        p = sum(
            m.matrix[h][a]
            for h in range(m.max_goals + 1) for a in range(m.max_goals + 1)
            if lo <= h + a <= hi
        )
        outcomes.append(_outcome(label, p))
    return MarketPrediction("goal-range", "Faixa de Gols", "gols", outcomes)


def _generate_home_team_total(m, home_team):
    outcomes = []
    for line in TEAM_GOALS_LINES:
        over = _team_goals_over_prob(m, "home", line)
        outcomes += [_outcome(f"{home_team} Over {line}", over), _outcome(f"{home_team} Under {line}", 1 - over)]
    return MarketPrediction("home-team-total", f"Total de Gols {home_team}", "individuais", outcomes)


def _generate_away_team_total(m, away_team):
    outcomes = []
    for line in TEAM_GOALS_LINES:
        over = _team_goals_over_prob(m, "away", line)
        outcomes += [_outcome(f"{away_team} Over {line}", over), _outcome(f"{away_team} Under {line}", 1 - over)]
    return MarketPrediction("away-team-total", f"Total de Gols {away_team}", "individuais", outcomes)


def _generate_clean_sheet(m, home_team, away_team):
    home_clean = sum(m.matrix[i][0] for i in range(m.max_goals + 1))  # visitante não marca
    away_clean = sum(m.matrix[0][i] for i in range(m.max_goals + 1))  # mandante não marca
    return MarketPrediction("clean-sheet", "Clean Sheet", "individuais", [
        _outcome(f"{home_team} sem sofrer gols", home_clean),
        _outcome(f"{away_team} sem sofrer gols", away_clean),
    ])


def _generate_team_to_score_2plus(m, home_team, away_team):
    return MarketPrediction("team-score-2plus", "Marcar 2+", "individuais", [
        _outcome(home_team, _team_goals_over_prob(m, "home", 1.5)),
        _outcome(away_team, _team_goals_over_prob(m, "away", 1.5)),
    ])


def _generate_team_to_score_3plus(m, home_team, away_team):
    return MarketPrediction("team-score-3plus", "Marcar 3+", "individuais", [
        _outcome(home_team, _team_goals_over_prob(m, "home", 2.5)),
        _outcome(away_team, _team_goals_over_prob(m, "away", 2.5)),
    ])


def _generate_asian_handicap(m):
    """
    Handicap asiático: soma uma vantagem/desvantagem virtual `line` ao
    placar do mandante antes de decidir quem "venceria". Linhas inteiras
    (-1.0, -2.0...) podem empatar exatamente na linha — chamado de "push":
    quando isso acontece, a aposta é devolvida (tratado aqui como um
    resultado 50/50 somado a cada lado, matematicamente equivalente a anular
    e devolver a metade do valor a cada "lado" da probabilidade). Linhas
    quebradas (-0.5, -1.5...) nunca empatam exatamente, então não têm push.
    """
    outcomes = []
    for line in HANDICAP_LINES:
        is_half_line = line % 1 != 0
        prob_home = 0.0
        prob_push = 0.0
        for h in range(m.max_goals + 1):
            for a in range(m.max_goals + 1):
                diff = h - a
                p = m.matrix[h][a]
                if diff > -line:
                    prob_home += p
                elif not is_half_line and diff == -line:
                    prob_push += p
        final_home = _clamp01(prob_home + prob_push * 0.5)
        final_away = _clamp01(1 - prob_home - prob_push * 0.5)
        label = f"+{line}" if line >= 0 else f"{line}"
        away_label = f"-{line}" if line > 0 else f"+{abs(line)}"
        outcomes += [_outcome(f"Mandante {label}", final_home), _outcome(f"Visitante {away_label}", final_away)]
    return MarketPrediction("asian-handicap", "Handicap Asiático", "handicap", outcomes)


def _generate_first_half_1x2(home, away):
    lh, la = calculate_half_time_lambdas(home, away, "first")
    hm = build_score_matrix(lh, la, 5)
    return MarketPrediction("first-half-1x2", "Resultado 1º Tempo", "tempos", [
        _outcome("Mandante", _home_win_prob(hm)), _outcome("Empate", _draw_prob(hm)), _outcome("Visitante", _away_win_prob(hm)),
    ])


def _generate_second_half_1x2(home, away):
    lh, la = calculate_half_time_lambdas(home, away, "second")
    hm = build_score_matrix(lh, la, 5)
    return MarketPrediction("second-half-1x2", "Resultado 2º Tempo", "tempos", [
        _outcome("Mandante", _home_win_prob(hm)), _outcome("Empate", _draw_prob(hm)), _outcome("Visitante", _away_win_prob(hm)),
    ])


def _generate_first_half_ou(home, away):
    lh, la = calculate_half_time_lambdas(home, away, "first")
    hm = build_score_matrix(lh, la, 5)
    outcomes = []
    for line in HALF_GOALS_LINES:
        over = _total_goals_over_prob(hm, line)
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("first-half-ou", "Gols 1º Tempo", "tempos", outcomes)


def _generate_second_half_ou(home, away):
    lh, la = calculate_half_time_lambdas(home, away, "second")
    hm = build_score_matrix(lh, la, 5)
    outcomes = []
    for line in HALF_GOALS_LINES:
        over = _total_goals_over_prob(hm, line)
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("second-half-ou", "Gols 2º Tempo", "tempos", outcomes)


def _generate_first_goal_scorer(m, home_team, away_team):
    """Aproximação: P(time marca primeiro) ≈ (λ_time / λ_total) × P(sai algum gol) — assume que, dado que um gol vai sair, a chance de ser de cada time é proporcional ao respectivo λ."""
    no_goals = m.matrix[0][0]
    total_lambda = m.lambda_home + m.lambda_away
    p_home_first = (m.lambda_home / total_lambda) * (1 - no_goals) if total_lambda > 0 else 0
    p_away_first = (m.lambda_away / total_lambda) * (1 - no_goals) if total_lambda > 0 else 0
    return MarketPrediction("first-goal", "Marcar Primeiro Gol", "tempos", [
        _outcome(home_team, p_home_first), _outcome(away_team, p_away_first), _outcome("Sem gols", no_goals),
    ])


def _generate_corners_ou(lambda_corners):
    outcomes = []
    for line in CORNERS_LINES:
        over = 1 - poisson_cdf(lambda_corners, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("corners-ou", "Escanteios Over / Under", "especiais", outcomes)


def _generate_cards_ou(lambda_cards):
    outcomes = []
    for line in CARDS_LINES:
        over = 1 - poisson_cdf(lambda_cards, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("cards-ou", "Cartões Over / Under", "especiais", outcomes)


def _generate_team_cards(home, away, home_team, away_team):
    outcomes = []
    for line in TEAM_CARDS_LINES:
        ho = 1 - poisson_cdf(home.yellow_cards_per_game, math.floor(line))
        outcomes += [_outcome(f"{home_team} Over {line}", ho), _outcome(f"{home_team} Under {line}", 1 - ho)]
        ao = 1 - poisson_cdf(away.yellow_cards_per_game, math.floor(line))
        outcomes += [_outcome(f"{away_team} Over {line}", ao), _outcome(f"{away_team} Under {line}", 1 - ao)]
    return MarketPrediction("team-cards", "Cartões por Time", "especiais", outcomes)


def _generate_shots_ou(home, away):
    lam = home.shots_per_game + away.shots_per_game
    outcomes = []
    for line in SHOTS_LINES:
        over = 1 - poisson_cdf(lam, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("shots-ou", "Finalizações Over / Under", "especiais", outcomes)


def _generate_shots_on_target_ou(home, away):
    lam = home.shots_on_target_per_game + away.shots_on_target_per_game
    outcomes = []
    for line in SHOTS_ON_TARGET_LINES:
        over = 1 - poisson_cdf(lam, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("shots-on-target-ou", "Finalizações no Alvo Over / Under", "especiais", outcomes)


def _generate_result_plus_over(m, home_team, away_team):
    buckets = {"home_over": 0.0, "home_under": 0.0, "draw_over": 0.0, "draw_under": 0.0, "away_over": 0.0, "away_under": 0.0}
    for h in range(m.max_goals + 1):
        for a in range(m.max_goals + 1):
            p = m.matrix[h][a]
            is_over = (h + a) > 2.5
            chave_resultado = "home" if h > a else ("draw" if h == a else "away")
            chave_gols = "over" if is_over else "under"
            buckets[f"{chave_resultado}_{chave_gols}"] += p
    return MarketPrediction("result-over", "Resultado + Over/Under", "combinados", [
        _outcome(f"{home_team} + Over 2.5", buckets["home_over"]),
        _outcome(f"{home_team} + Under 2.5", buckets["home_under"]),
        _outcome("Empate + Over 2.5", buckets["draw_over"]),
        _outcome("Empate + Under 2.5", buckets["draw_under"]),
        _outcome(f"{away_team} + Over 2.5", buckets["away_over"]),
        _outcome(f"{away_team} + Under 2.5", buckets["away_under"]),
    ])


def _generate_result_plus_btts(m, home_team, away_team):
    buckets = {"home_sim": 0.0, "home_nao": 0.0, "draw_sim": 0.0, "draw_nao": 0.0, "away_sim": 0.0, "away_nao": 0.0}
    for h in range(m.max_goals + 1):
        for a in range(m.max_goals + 1):
            p = m.matrix[h][a]
            is_btts = h >= 1 and a >= 1
            chave_resultado = "home" if h > a else ("draw" if h == a else "away")
            chave_btts = "sim" if is_btts else "nao"
            buckets[f"{chave_resultado}_{chave_btts}"] += p
    return MarketPrediction("result-btts", "Resultado + Ambos Marcam", "combinados", [
        _outcome(f"{home_team} + BTTS Sim", buckets["home_sim"]),
        _outcome(f"{home_team} + BTTS Não", buckets["home_nao"]),
        _outcome("Empate + BTTS Sim", buckets["draw_sim"]),
        _outcome("Empate + BTTS Não", buckets["draw_nao"]),
        _outcome(f"{away_team} + BTTS Sim", buckets["away_sim"]),
        _outcome(f"{away_team} + BTTS Não", buckets["away_nao"]),
    ])


def _generate_team_corners_ou(home, away, home_team, away_team):
    outcomes = []
    for line in TEAM_CORNERS_LINES:
        ho = 1 - poisson_cdf(home.corners_per_game, math.floor(line))
        outcomes += [_outcome(f"{home_team} Over {line}", ho), _outcome(f"{home_team} Under {line}", 1 - ho)]
        ao = 1 - poisson_cdf(away.corners_per_game, math.floor(line))
        outcomes += [_outcome(f"{away_team} Over {line}", ao), _outcome(f"{away_team} Under {line}", 1 - ao)]
    return MarketPrediction("team-corners", "Escanteios por Time", "especiais", outcomes)


def _generate_half_time_corners(home, away):
    lambda_first = home.first_half_corners_per_game + away.first_half_corners_per_game
    lambda_second = home.second_half_corners_per_game + away.second_half_corners_per_game
    outcomes = []
    for line in HALF_CORNERS_LINES:
        fo = 1 - poisson_cdf(lambda_first, math.floor(line))
        outcomes += [_outcome(f"1º Tempo Over {line}", fo), _outcome(f"1º Tempo Under {line}", 1 - fo)]
        so = 1 - poisson_cdf(lambda_second, math.floor(line))
        outcomes += [_outcome(f"2º Tempo Over {line}", so), _outcome(f"2º Tempo Under {line}", 1 - so)]
    return MarketPrediction("half-corners", "Escanteios por Tempo", "especiais", outcomes)


def _generate_gk_saves_ou(home, away):
    lam = home.gk_saves_per_game + away.gk_saves_per_game
    outcomes = []
    for line in GK_SAVES_LINES:
        over = 1 - poisson_cdf(lam, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("gk-saves-ou", "Defesas do Goleiro", "especiais", outcomes)


def _generate_big_saves_ou(home, away):
    lam = home.big_saves_per_game + away.big_saves_per_game
    outcomes = []
    for line in BIG_SAVES_LINES:
        over = 1 - poisson_cdf(lam, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("big-saves-ou", "Grandes Defesas", "especiais", outcomes)


def _generate_fouls_ou(home, away):
    lam = home.fouls_per_game + away.fouls_per_game
    outcomes = []
    for line in FOULS_LINES:
        over = 1 - poisson_cdf(lam, math.floor(line))
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("fouls-ou", "Total de Faltas", "especiais", outcomes)


def _generate_passes_ou(home, away):
    """Passes têm contagem alta (~400-600 no total) — usa a aproximação Normal da Poisson em vez da PMF exata, muito mais barata computacionalmente para λ grande."""
    lam = home.passes_per_game + away.passes_per_game
    outcomes = []
    for line in PASSES_LINES:
        over = _normal_poisson_complement(line, lam)
        outcomes += [_outcome(f"Over {line}", over), _outcome(f"Under {line}", 1 - over)]
    return MarketPrediction("passes-ou", "Total de Passes", "especiais", outcomes)


def _normal_poisson_complement(x: float, lam: float) -> float:
    """
    Aproximação Normal de P(Poisson(λ) > x) — precisa para λ grande (Teorema
    Central do Limite: a soma de muitos eventos raros se aproxima de uma
    Normal). Usa "correção de continuidade" (+0.5) porque a Poisson é
    discreta e a Normal é contínua.
    """
    if lam <= 0:
        return 0.0
    std = math.sqrt(lam)
    z = (x + 0.5 - lam) / std
    return _clamp01(0.5 * (1 - math.erf(z / math.sqrt(2))))
