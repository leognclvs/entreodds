"""
Camada de serviço do app `liga` — tradução das principais funções SQL
`liga_registrar_pontos`, `liga_obter_ou_criar_grupo`, `liga_formar_grupos`,
`liga_processar_fim_temporada` e `liga_conceder_titulos_e_recompensas` do
projeto original.

Nota de escopo: a "movimentação diária" do original (um processo que roda
todo dia num horário configurado, cuidando de transições parciais durante a
temporada) não é replicada byte a byte aqui — este módulo implementa o
mecanismo completo de PONTUAÇÃO (o que roda o tempo todo, a cada palpite
resolvido) e de PROCESSAMENTO DE FIM DE TEMPORADA (promoção/rebaixamento,
títulos, recompensas), que é o núcleo da regra de negócio. Rodar
`processar_fim_temporada` automaticamente no horário configurado em
`LigaConfigGlobal.horario_movimentacao_diaria` é responsabilidade de um
agendador em produção (Celery beat ou cron chamando o comando de
management `processar_fim_temporada_liga`) — ver README.
"""

import random
import uuid

from django.db import transaction
from django.utils import timezone

from .models import (
    ORDEM_NIVEL,
    LigaConfigGlobal,
    LigaDivisao,
    LigaGrupo,
    LigaGrupoMembro,
    LigaHistoricoMovimentacao,
    LigaMembroAtual,
    LigaNivel,
    LigaRecompensa,
    LigaResultadoMovimentacao,
    LigaTemporada,
    LigaTemporadaStatus,
    LigaTitulo,
    LigaTituloTipo,
)


def obter_ou_criar_grupo(*, temporada: LigaTemporada, divisao: LigaDivisao, geo_bairro=None, geo_cidade=None, geo_regional=None, geo_estado=None, geo_pais=None) -> LigaGrupo:
    """
    Encontra um grupo com vaga para o escopo geográfico dado (só os campos
    `geo_*` relevantes para o NÍVEL da divisão são considerados — uma
    divisão `nacional` ignora todos eles) ou cria um grupo novo (numerado
    sequencialmente) quando o(s) existente(s) já estão no limite de
    `LigaDivisaoConfig.max_participantes_por_grupo`.
    """
    config = divisao.config
    filtro_geo = {}
    if divisao.nivel == LigaNivel.BAIRRO:
        filtro_geo = {"geo_bairro": geo_bairro}
    elif divisao.nivel == LigaNivel.CIDADE:
        filtro_geo = {"geo_cidade": geo_cidade}
    elif divisao.nivel == LigaNivel.REGIONAL:
        filtro_geo = {"geo_regional": geo_regional}
    elif divisao.nivel == LigaNivel.ESTADUAL:
        filtro_geo = {"geo_estado": geo_estado}
    # nacional: sem filtro geográfico — todo mundo nessa divisão está no mesmo escopo.

    grupos = LigaGrupo.objects.filter(temporada=temporada, divisao=divisao, **filtro_geo).order_by("grupo_numero")
    for grupo in grupos:
        if grupo.membros.count() < config.max_participantes_por_grupo:
            return grupo

    proximo_numero = (grupos.count()) + 1
    return LigaGrupo.objects.create(temporada=temporada, divisao=divisao, grupo_numero=proximo_numero, **filtro_geo)


@transaction.atomic
def registrar_pontos(*, user, prediction) -> None:
    """
    Soma pontos ao usuário no grupo em que ele está atualmente, na temporada
    ATIVA — só se a temporada estiver ativa e o usuário estiver "vivo" num
    grupo (já passou por `formar_grupos` nesta temporada). Réplica de
    `liga_registrar_pontos()`.

    Fórmula de pontuação (configurável em `LigaConfigGlobal.formula_pontos`):

        pontos_do_palpite = multiplicador_odd × odd     [se ganhou]
        pontos_do_palpite = 0                            [se perdeu ou anulado]

    Quanto maior a odd do palpite (= mais difícil/menos provável), mais
    pontos vale acertar — o padrão é `multiplicador_odd = 10` (ex.: acertar
    um palpite de odd 2.50 vale 25 pontos).
    """
    temporada = LigaTemporada.objects.filter(status=LigaTemporadaStatus.ATIVA, is_honorific=False).order_by("-numero").first()
    if temporada is None:
        return

    membro_grupo = LigaGrupoMembro.objects.filter(grupo__temporada=temporada, user=user).select_related("grupo").first()
    if membro_grupo is None:
        return  # usuário não está em nenhum grupo desta temporada — nada a pontuar

    config = LigaConfigGlobal.carregar()
    multiplicador_odd = config.formula_pontos.get("multiplicador_odd", 10)

    if prediction.status == "ganhou":
        pontos = multiplicador_odd * float(prediction.odds)
        membro_grupo.pontos += round(pontos, 2)
        membro_grupo.vitorias += 1
    elif prediction.status == "perdeu":
        membro_grupo.derrotas += 1
    else:  # anulada
        membro_grupo.anuladas += 1

    membro_grupo.total_previsoes += 1
    membro_grupo.save(update_fields=["pontos", "vitorias", "derrotas", "anuladas", "total_previsoes"])

    LigaMembroAtual.objects.filter(user=user).update(ultimo_pontos=membro_grupo.pontos, updated_at=timezone.now())


@transaction.atomic
def formar_grupos(temporada: LigaTemporada) -> int:
    """
    Distribui todos os usuários com origem geográfica definida (ver
    `apps.accounts.Profile.geo_bairro`) em grupos da divisão `bairro` desta
    temporada — o ponto de entrada de todo usuário na Liga. Usuários que já
    tiverem uma posição melhor que `bairro` (promovidos de temporadas
    anteriores) entram na divisão em que já estavam, não voltam ao início.
    Devolve quantos usuários foram alocados.

    Idempotente: rodar de novo não duplica ninguém (`get_or_create` em
    `LigaGrupoMembro`, chave única `(grupo, user)`).
    """
    from apps.accounts.models import Profile

    divisao_bairro = LigaDivisao.objects.filter(nivel=LigaNivel.BAIRRO).order_by("ordem").first()
    if divisao_bairro is None:
        return 0

    alocados = 0
    for profile in Profile.objects.filter(geo_bairro__isnull=False).select_related(
        "geo_bairro", "geo_cidade", "geo_regional", "geo_estado", "geo_pais",
    ):
        if temporada.is_honorific:
            if not profile.is_bot:
                from apps.studio.community import membership
                with transaction.atomic():
                    LigaTemporada.objects.select_for_update().get(pk=temporada.pk)
                    membership(profile.user, temporada)
                    alocados += 1
            continue
        posicao_atual = LigaMembroAtual.objects.filter(user=profile.user).select_related("divisao").first()
        divisao = posicao_atual.divisao if posicao_atual else divisao_bairro

        grupo = obter_ou_criar_grupo(
            temporada=temporada, divisao=divisao,
            geo_bairro=profile.geo_bairro, geo_cidade=profile.geo_cidade,
            geo_regional=profile.geo_regional, geo_estado=profile.geo_estado, geo_pais=profile.geo_pais,
        )
        _created = LigaGrupoMembro.objects.get_or_create(grupo=grupo, user=profile.user)[1]
        if _created:
            alocados += 1

        LigaMembroAtual.objects.update_or_create(
            user=profile.user,
            defaults={
                "divisao": divisao, "grupo": grupo,
                "geo_bairro": profile.geo_bairro, "geo_cidade": profile.geo_cidade,
                "geo_regional": profile.geo_regional, "geo_estado": profile.geo_estado, "geo_pais": profile.geo_pais,
            },
        )

    return alocados


def _ordem_geral(divisao: LigaDivisao) -> tuple[int, int]:
    """
    Posição da divisão na pirâmide INTEIRA (todos os níveis, todas as
    sub-divisões de cada um, numa fila só) — `(nível, ordem dentro do
    nível)`, ex.: Bairro III = (0, 2), Municipal III = (1, 1). Usada por
    `_divisao_acima`/`_divisao_abaixo` pra subir/descer um degrau de cada
    vez, seja dentro do mesmo nível geográfico (Bairro III → Bairro II) ou
    cruzando pro próximo nível quando chega no topo/fundo do atual (Bairro
    Elite → Municipal III).
    """
    return (ORDEM_NIVEL[divisao.nivel], divisao.ordem)


def _divisao_acima(divisao: LigaDivisao) -> LigaDivisao | None:
    """A próxima divisão ACIMA na pirâmide inteira — a de menor `_ordem_geral` entre as que são maiores que a atual."""
    chave = _ordem_geral(divisao)
    candidatas = [d for d in LigaDivisao.objects.exclude(pk=divisao.pk) if _ordem_geral(d) > chave]
    return min(candidatas, key=_ordem_geral, default=None)


def _divisao_abaixo(divisao: LigaDivisao) -> LigaDivisao | None:
    """A próxima divisão ABAIXO na pirâmide inteira — a de maior `_ordem_geral` entre as que são menores que a atual."""
    chave = _ordem_geral(divisao)
    candidatas = [d for d in LigaDivisao.objects.exclude(pk=divisao.pk) if _ordem_geral(d) < chave]
    return max(candidatas, key=_ordem_geral, default=None)


@transaction.atomic
def processar_fim_temporada(temporada: LigaTemporada) -> dict:
    """
    Processa o fim de uma temporada: para CADA grupo, ordena os membros por
    pontos (critério de desempate: vitórias, depois total de previsões —
    réplica de `criterio_desempate` padrão), marca a posição final de cada
    um, promove os melhores (`vagas_promocao`) para a divisão de cima,
    rebaixa os piores (`vagas_rebaixamento`) para a divisão de baixo (ou de
    volta à origem geográfica, se `rebaixa_para_origem`), registra a
    movimentação no histórico e concede títulos/recompensas (ver
    `_conceder_titulos_e_recompensas`).

    Marca a temporada como `encerrada` ao final e dispara
    `liga_temporada_finalizada` para `apps.billing` distribuir o Tackle das
    recompensas.
    """
    if temporada.is_honorific:
        from apps.studio.community import close_season
        return close_season(temporada)
    if temporada.status != LigaTemporadaStatus.ATIVA:
        raise ValueError("Só é possível processar o fim de uma temporada ativa.")

    recompensas_concedidas = []

    for grupo in temporada.grupos.select_related("divisao").all():
        config = grupo.divisao.config
        membros = list(grupo.membros.select_related("user").order_by("-pontos", "-vitorias", "-total_previsoes"))
        if temporada.is_honorific:
            from apps.studio.community import leaderboard
            order = {row['user_id']: index for index, row in enumerate(leaderboard(temporada, group=grupo.pk))}
            membros.sort(key=lambda member: order.get(str(member.user_id), len(order)))

        divisao_acima = _divisao_acima(grupo.divisao)
        divisao_abaixo = _divisao_abaixo(grupo.divisao)
        divisao_origem = LigaDivisao.objects.filter(nivel=LigaNivel.BAIRRO).order_by("ordem").first()

        for i, membro in enumerate(membros):
            posicao = i + 1
            membro.posicao = posicao

            if posicao <= config.vagas_promocao and divisao_acima is not None:
                membro.resultado = LigaResultadoMovimentacao.PROMOVIDO
                destino = divisao_acima
                tipo_historico = LigaResultadoMovimentacao.PROMOVIDO
            elif posicao > len(membros) - config.vagas_rebaixamento and (divisao_abaixo is not None or config.rebaixa_para_origem):
                if config.rebaixa_para_origem and divisao_origem is not None:
                    membro.resultado = LigaResultadoMovimentacao.REBAIXADO_ORIGEM
                    destino = divisao_origem
                    tipo_historico = LigaResultadoMovimentacao.REBAIXADO_ORIGEM
                else:
                    membro.resultado = LigaResultadoMovimentacao.REBAIXADO
                    destino = divisao_abaixo
                    tipo_historico = LigaResultadoMovimentacao.REBAIXADO
            else:
                membro.resultado = LigaResultadoMovimentacao.MANTIDO
                destino = grupo.divisao
                tipo_historico = None

            membro.save(update_fields=["posicao", "resultado"])

            if tipo_historico is not None:
                LigaHistoricoMovimentacao.objects.create(
                    user=membro.user, temporada=temporada, tipo=tipo_historico,
                    divisao_origem=grupo.divisao, divisao_destino=destino,
                    grupo_origem=grupo, posicao_final_origem=posicao,
                )
                LigaMembroAtual.objects.filter(user=membro.user).update(divisao=destino, grupo=None, updated_at=timezone.now())

            from apps.core.product_features import legacy_games_enabled
            for recompensa in (LigaRecompensa.objects.filter(divisao=grupo.divisao, ativo=True, posicao_min__lte=posicao, posicao_max__gte=posicao) if legacy_games_enabled() and not temporada.is_honorific else []):
                recompensas_concedidas.append({"user": membro.user, "divisao": grupo.divisao, "tackle_amount": recompensa.tackle_amount})

        _conceder_titulos(temporada=temporada, grupo=grupo, membros_ordenados=membros)

    temporada.status = LigaTemporadaStatus.ENCERRADA
    temporada.save(update_fields=["status"])

    # Import local — ver a nota equivalente em signals.py sobre o ciclo
    # signals <-> services.
    from .signals import liga_temporada_finalizada

    liga_temporada_finalizada.send(sender=LigaTemporada, temporada=temporada, recompensas=recompensas_concedidas)
    return {"grupos_processados": temporada.grupos.count(), "recompensas": len(recompensas_concedidas)}


def _conceder_titulos(*, temporada: LigaTemporada, grupo: LigaGrupo, membros_ordenados: list[LigaGrupoMembro]) -> None:
    """1º/2º/3º colocado de cada grupo ganham um `LigaTitulo` — puramente honorífico, não afeta Tackle (isso é `LigaRecompensa`)."""
    tipos = [LigaTituloTipo.CAMPEAO, LigaTituloTipo.VICE, LigaTituloTipo.TERCEIRO]
    for membro, tipo in zip(membros_ordenados[:3], tipos):
        LigaTitulo.objects.get_or_create(
            user=membro.user, temporada=temporada, grupo=grupo,
            defaults={"divisao": grupo.divisao, "tipo": tipo},
        )


#: Réplica dos arrays de nomes/sobrenomes de `liga_criar_bots()` no original — usados só pra gerar um nome de exibição plausível, não têm nenhum significado além disso.
_BOT_NOMES = [
    "Lucas", "Gabriel", "Matheus", "Rafael", "Bruno", "Felipe", "Gustavo", "Rodrigo", "Thiago", "Vinícius",
    "Leonardo", "Eduardo", "Diego", "Marcelo", "André", "Fernando", "Ricardo", "Daniel", "Pedro", "Paulo",
    "Carlos", "João", "Marcos", "Anderson", "Alexandre", "Sérgio", "Fábio", "Renato", "César", "Igor",
    "Júlia", "Mariana", "Camila", "Amanda", "Fernanda", "Juliana", "Bruna", "Larissa", "Beatriz", "Letícia",
    "Gabriela", "Aline", "Patrícia", "Vanessa", "Priscila", "Débora", "Carolina", "Natália", "Bianca", "Rafaela",
]
_BOT_SOBRENOMES = [
    "Silva", "Santos", "Oliveira", "Souza", "Rodrigues", "Ferreira", "Alves", "Pereira", "Lima", "Gomes",
    "Costa", "Ribeiro", "Martins", "Carvalho", "Almeida", "Lopes", "Soares", "Fernandes", "Vieira", "Barbosa",
    "Rocha", "Dias", "Nascimento", "Andrade", "Moreira", "Nunes", "Marques", "Machado", "Mendes", "Freitas",
]


@transaction.atomic
def criar_bots(*, bairro, quantidade: int, pontos_min: int = 0, pontos_max: int = 10) -> int:
    """
    Cria `quantidade` usuários-bot (`Profile.is_bot=True`) com origem
    geográfica fixada em `bairro`, e já os aloca num grupo da divisão
    `bairro` da temporada ativa (se houver uma) — réplica de
    `liga_criar_bots()` do original, usado por staff pra preencher grupos
    de bairros com poucos usuários reais (ver
    `LigaDivisaoConfig.min_participantes_para_abrir_grupo`).

    Diferente do original (que criava todos os bots primeiro e depois
    reprocessava `liga_formar_grupos()` inteiro, usando uma janela de "% 1
    minuto atrás" pra achar os bots recém-criados e ajustar a pontuação),
    aqui cada bot já nasce com grupo e pontuação certos — não precisa desse
    contorno porque o loop já sabe exatamente qual bot está criando.
    """
    if not (1 <= quantidade <= 500):
        raise ValueError("Quantidade inválida (1-500).")

    from apps.accounts.models import Profile, User
    from apps.accounts.services import definir_origem_geografica, gerar_username_unico

    temporada_ativa = LigaTemporada.objects.filter(status=LigaTemporadaStatus.ATIVA).order_by("-numero").first()
    divisao_bairro = LigaDivisao.objects.filter(nivel=LigaNivel.BAIRRO).order_by("ordem").first()

    for _ in range(quantidade):
        nome = f"{random.choice(_BOT_NOMES)} {random.choice(_BOT_SOBRENOMES)}"
        user = User.objects.create_user(email=f"bot-{uuid.uuid4()}@bots.entreodds.internal", password=None)
        profile = Profile.objects.create(user=user, name=nome, username=gerar_username_unico(nome), is_bot=True)
        definir_origem_geografica(profile, bairro)

        if temporada_ativa is not None and not temporada_ativa.is_honorific and divisao_bairro is not None:
            grupo = obter_ou_criar_grupo(
                temporada=temporada_ativa, divisao=divisao_bairro,
                geo_bairro=profile.geo_bairro, geo_cidade=profile.geo_cidade,
                geo_regional=profile.geo_regional, geo_estado=profile.geo_estado, geo_pais=profile.geo_pais,
            )
            pontos = random.randint(pontos_min, max(pontos_min, pontos_max))
            LigaGrupoMembro.objects.create(grupo=grupo, user=user, pontos=pontos)
            LigaMembroAtual.objects.update_or_create(
                user=user,
                defaults={
                    "divisao": divisao_bairro, "grupo": grupo,
                    "geo_bairro": profile.geo_bairro, "geo_cidade": profile.geo_cidade,
                    "geo_regional": profile.geo_regional, "geo_estado": profile.geo_estado, "geo_pais": profile.geo_pais,
                    "ultimo_pontos": pontos,
                },
            )

    return quantidade


def apagar_bot(user_id) -> None:
    """Apaga um bot por completo — réplica de `liga_apagar_bot()`. Recusa apagar qualquer usuário que não seja `is_bot=True` (proteção contra apagar conta real por engano)."""
    from apps.accounts.models import Profile, User

    if not Profile.objects.filter(user_id=user_id, is_bot=True).exists():
        raise ValueError("Usuário não é um bot — apagar contas reais não é permitido por esta função.")
    User.objects.filter(id=user_id).delete()


def apagar_bots_do_bairro(bairro) -> int:
    """Apaga todos os bots de um bairro de uma vez — réplica de `liga_apagar_bots_do_bairro()`. Devolve quantos foram apagados."""
    from apps.accounts.models import Profile, User

    ids = list(Profile.objects.filter(is_bot=True, geo_bairro=bairro).values_list("user_id", flat=True))
    User.objects.filter(id__in=ids).delete()
    return len(ids)
