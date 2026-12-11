"""Híbrido C4 SÓ no placar exato (decisão H57), atrás de uma chave reversível. Todo o resto continua no motor v0.

O que é: o placar exato passa a vir do Poisson com as MÉDIAS DE GOLS DA COMPETIÇÃO (casa e fora), em vez da força de cada time (v0). A matriz
de placares vai de 0 a 10 gols e é normalizada (soma 1). λ_casa = (Σ gols de mandantes da competição + 10 · média global de mandantes) /
(jogos da competição + 10), e o análogo para o visitante, usando só jogos ENCERRADOS ANTES da data da partida (mesma definição do baseline
"Poisson-liga" do backtest, `experimentos/baselines_b.poisson_liga`; 10 pseudo-jogos de shrinkage).

Chave (reversível, lida a cada chamada, sem reiniciar o servidor se a variável de ambiente mudar no processo):
    PREDICTION_EXACT_SCORE_ENGINE = v0 (padrão: nada muda)  |  hibrido
Rollback: remover a variável ou colocar `v0`. Nada é gravado no banco e o lacrado/selo não são tocados.

Onde vale (só apresentação do jogo, a aba "Previsões"): MatchPredictionView e a previsão pré-jogo da página da partida. NÃO vale para o Bolão,
para o jogo ao vivo (condicionamento por placar e minuto, que usa o λ do v0), nem para os demais mercados (1X2, totais, Ambos Marcam, faixa de
gols, escanteios, cartões...), que seguem no v0.
"""
import math
import os
from dataclasses import dataclass, replace

from django.core.cache import cache
from django.db.models import Count, Sum

from . import engine

ENV = "PREDICTION_EXACT_SCORE_ENGINE"
MODEL_ID = "hibrido-c4-placar-exato"
PSEUDO_JOGOS = 10
MU_CASA_INICIAL, MU_FORA_INICIAL = 1.5, 1.2        # só no arranque a frio (nenhum jogo anterior), como no backtest
MAX_GOLS = 10
CACHE_SECONDS = 300


@dataclass
class MarketPredictionHibrido(engine.MarketPrediction):
    """Mesmo mercado, com a marca do modelo (só este mercado ganha o campo `model` na resposta)."""
    model: str = MODEL_ID


def ativo():
    return os.environ.get(ENV, "v0").strip().lower() == "hibrido"


def lambdas_liga(competition_id, before):
    """(λ_casa, λ_fora, nº de jogos da competição) com os jogos encerrados antes de `before`. 2 consultas de agregação; cache curto."""
    from apps.catalog.models import Match
    key = f"hibrido:lambdas:{competition_id}:{before.strftime('%Y%m%d%H')}"
    hit = cache.get(key)
    if hit:
        return hit
    base = Match.objects.filter(status="finished", date__lt=before, home_score__isnull=False, away_score__isnull=False)
    glob = base.aggregate(n=Count("pk"), h=Sum("home_score"), a=Sum("away_score"))
    comp = base.filter(competition_id=competition_id).aggregate(n=Count("pk"), h=Sum("home_score"), a=Sum("away_score"))
    mg_c = glob["h"] / glob["n"] if glob["n"] else MU_CASA_INICIAL
    mg_f = glob["a"] / glob["n"] if glob["n"] else MU_FORA_INICIAL
    n = comp["n"] or 0
    out = (((comp["h"] or 0) + PSEUDO_JOGOS * mg_c) / (n + PSEUDO_JOGOS), ((comp["a"] or 0) + PSEUDO_JOGOS * mg_f) / (n + PSEUDO_JOGOS), n)
    cache.set(key, out, CACHE_SECONDS)
    return out


def matriz_normalizada(lh, la):
    """Matriz de placares 0..10 do Poisson independente, normalizada para somar 1."""
    m = [[engine.poisson_pmf(lh, h) * engine.poisson_pmf(la, a) for a in range(MAX_GOLS + 1)] for h in range(MAX_GOLS + 1)]
    total = sum(sum(linha) for linha in m)
    return [[p / total for p in linha] for linha in m]


def mercado_placar_exato(lh, la):
    m = matriz_normalizada(lh, la)
    placares = sorted(((f"{h} x {a}", m[h][a]) for h in range(7) for a in range(7)), key=lambda s: s[1], reverse=True)[:engine.TOP_SCORES_TO_SHOW]
    base = engine.MarketPrediction("exact-score", "Placar Exato", "gols", [engine._outcome(label, p) for label, p in placares])
    return MarketPredictionHibrido(id=base.id, name=base.name, category=base.category, outcomes=base.outcomes)


def aplicar_placar_exato(previsao, competition_id, before):
    """Devolve a previsão com SÓ o mercado `exact-score` trocado pelo do híbrido; os demais mercados e os λ do v0 ficam intactos.
    Sem competição (ou chave desligada): devolve a mesma previsão."""
    if not ativo() or not competition_id or previsao is None:
        return previsao
    lh, la, _ = lambdas_liga(competition_id, before)
    mercados = [mercado_placar_exato(lh, la) if m.id == "exact-score" else m for m in previsao.markets]
    return replace(previsao, markets=mercados)


def validar_matriz(lh, la):
    """Soma da matriz (deve ser 1): usada nos testes."""
    return math.fsum(sum(linha) for linha in matriz_normalizada(lh, la))
