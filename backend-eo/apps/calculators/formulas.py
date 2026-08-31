"""
Fórmulas matemáticas de apostas de valor (value betting).

Este módulo é uma tradução DIRETA e FIEL de
`src/prediction-engine/fair-odds.ts` do projeto original (TypeScript) para
Python — mesmas fórmulas, mesmos nomes de conceito, comentários explicando o
raciocínio por trás de cada uma. São funções puras (não dependem de banco de
dados, não têm efeito colateral, sempre devolvem o mesmo resultado para a
mesma entrada) de propósito: isso as torna triviais de testar isoladamente e
de reaproveitar em qualquer lugar do sistema que precise desses cálculos —
`apps.odds.BettingOpportunity`, `apps.calculators.PublicPrediction`,
`apps.predictions` (motor de previsão) todos usam estas mesmas funções.

Conceitos usados em todo o módulo:

- **Probabilidade** é sempre um número entre 0 e 1 (não uma porcentagem
  0-100). Ex.: 60% de chance = 0.6.
- **Odd decimal** (o padrão europeu, usado em todo o projeto) é o valor pelo
  qual a aposta é multiplicada em caso de vitória, INCLUINDO a stake
  original. Uma odd de 2.00 significa: aposte R$10, ganhe R$20 no total
  (R$10 de lucro + R$10 da stake de volta). Uma odd sempre é >= 1.00 (odd
  1.00 = "sem risco, sem retorno", o piso teórico).
"""

from decimal import ROUND_HALF_UP, Decimal

Numero = Decimal | float | int


def probabilidade_para_odd_justa(probabilidade: float) -> Decimal:
    """
    Converte uma probabilidade estimada na "odd justa" correspondente — a
    odd que faria essa aposta ter EV exatamente zero (nem vantagem para o
    apostador, nem para a casa).

    Fórmula: odd_justa = 1 / probabilidade

    Intuição: se algo tem 50% de chance de acontecer (probabilidade = 0.5),
    a odd justa é 1/0.5 = 2.00 — na média, ao longo de muitas apostas
    iguais a essa, o dinheiro ganho nas vitórias empata exatamente com o
    dinheiro perdido nas derrotas.
    """
    if probabilidade <= 0:
        # Evento "impossível": não existe odd finita que descreva isso —
        # devolvemos um teto alto em vez de lançar erro ou devolver
        # infinito, para o valor continuar utilizável em cálculos/exibição
        # (mesmo comportamento do `fair-odds.ts` original).
        return Decimal("999.99")
    if probabilidade >= 1:
        # Evento "certo": a odd justa mínima possível é 1.00 (sem risco).
        return Decimal("1.00")
    odd = Decimal(1) / Decimal(str(probabilidade))
    return odd.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def odd_para_probabilidade_implicita(odd: float) -> Decimal:
    """
    Converte uma odd oferecida pela casa de apostas na probabilidade que ELA
    está implicitamente atribuindo ao evento — o caminho inverso de
    `probabilidade_para_odd_justa`.

    Fórmula: probabilidade_implicita = 1 / odd

    IMPORTANTE: esta probabilidade "crua" inclui a margem da casa (o
    "overround"/"vig") — a soma das probabilidades implícitas de todas as
    seleções de um mercado normalmente passa de 100% (ex.: 106%), porque a
    casa embute aí a própria margem de lucro. Para comparar com uma
    probabilidade "de verdade" (a que o modelo estimou), remova a margem
    primeiro com `remover_margem_do_mercado`.
    """
    if odd <= 1:
        return Decimal(1)
    return Decimal(1) / Decimal(str(odd))


def remover_margem_do_mercado(odds: list[float | None]) -> list[Decimal | None]:
    """
    Remove o overround (a margem/"vig" da casa) de um conjunto de odds do
    MESMO mercado, normalizando as probabilidades implícitas para que a soma
    delas dê exatamente 100% — processo chamado de "devig".

    Por que isso importa: comparar a probabilidade do seu modelo contra a
    implícita CRUA de uma única odd subestima sistematicamente o valor real
    de uma aposta, porque parte da diferença é só a margem da casa, não uma
    "vantagem" de verdade. Um mercado típico de Match Winner (Casa/Empate/
    Fora) soma ~106-108% de probabilidade implícita bruta — sem remover essa
    margem, o EV calculado fica sempre pessimista demais.

    Método usado — normalização proporcional simples: cada probabilidade
    implícita é dividida pela SOMA de todas as implícitas do mercado. É o
    método padrão quando não se sabe qual fatia da margem cada seleção
    carrega individualmente (a casa não divulga isso) — adequado aqui porque
    todas as odds do mercado vêm da mesma casa/consulta.

        probabilidade_real[i] = probabilidade_implicita[i] / Σ(probabilidade_implicita)

    Recebe uma lista (podendo ter `None` para seleções sem odd disponível) e
    devolve uma lista do mesmo tamanho, na mesma ordem, com `None` preservado
    nas mesmas posições.
    """
    implicitas = [odd_para_probabilidade_implicita(o) if o is not None else None for o in odds]
    soma = sum((p for p in implicitas if p is not None), Decimal(0))
    if soma <= 0:
        return implicitas
    return [(p / soma) if p is not None else None for p in implicitas]


def calcular_ev(probabilidade_justa: float, odd_oferecida: float) -> Decimal:
    """
    Calcula o Valor Esperado (Expected Value, EV) de uma aposta: em média,
    quanto se ganha ou perde por unidade apostada, ao repetir essa MESMA
    aposta (mesma probabilidade real, mesma odd) infinitas vezes.

    Fórmula: EV = p × (odd − 1) − (1 − p)

    De onde vem: apostando 1 unidade,
    - com probabilidade `p`, a aposta GANHA e o lucro é `odd - 1` (a odd
      menos a própria stake, que só "volta", não é lucro);
    - com probabilidade `(1 - p)`, a aposta PERDE e o prejuízo é a stake
      inteira, ou seja, `-1`.
    O valor esperado é a média ponderada desses dois resultados:
    `p × (odd - 1) + (1 - p) × (-1)`, que simplificado dá a fórmula acima.

    EV > 0 → aposta de valor (a odd oferecida é melhor do que deveria, dada
    a probabilidade real). EV < 0 → aposta ruim mesmo que a chance de ganhar
    pareça alta (uma odd baixa pode ainda ser uma aposta ruim).
    """
    p = Decimal(str(probabilidade_justa))
    odd = Decimal(str(odd_oferecida))
    return p * (odd - 1) - (1 - p)


def eh_aposta_de_valor(probabilidade_justa: float, odd_oferecida: float) -> bool:
    """Atalho: `True` quando `calcular_ev(...)` é estritamente positivo."""
    return calcular_ev(probabilidade_justa, odd_oferecida) > 0


def calcular_fracao_kelly(probabilidade_justa: float, odd_oferecida: float) -> Decimal:
    """
    Critério de Kelly: qual FRAÇÃO da banca apostar para maximizar o
    crescimento geométrico esperado da banca a longo prazo (não o lucro
    esperado de UMA aposta — o crescimento COMPOSTO ao reinvestir os
    ganhos repetidamente).

    Fórmula: f* = (odd × p − 1) / (odd − 1)

    Essa fórmula vem de maximizar `E[log(1 + f×(resultado))]` em vez de
    `E[resultado]` — o logaritmo penaliza fortemente perdas grandes (porque
    perder 50% da banca exige GANHAR 100% só para voltar ao ponto de
    partida), então o valor ótimo é sempre mais conservador do que "apostar
    tudo na maior EV". O resultado é limitado (clampado) em `[0, 1]`: nunca
    negativo (se o EV é negativo, o ótimo é simplesmente NÃO apostar, não
    "apostar contra" — essa fórmula não modela apostar no resultado
    oposto) e nunca acima de 100% da banca.

    Fração de Kelly "fracionário" (meio-Kelly, quarto-Kelly): multiplicar
    o resultado desta função por 0.5 ou 0.25 é uma prática comum para
    reduzir a volatilidade, ao custo de crescimento esperado menor — a
    escolha de qual fração usar fica a cargo de quem consome este valor
    (ver `SimulatedBet.stake_type` em `models.py`, que suporta
    kelly/kelly_meio/kelly_quarto).
    """
    odd = Decimal(str(odd_oferecida))
    if odd <= 1:
        return Decimal(0)
    p = Decimal(str(probabilidade_justa))
    fracao = (odd * p - 1) / (odd - 1)
    return max(Decimal(0), min(Decimal(1), fracao))
