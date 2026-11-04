"""Free, honorary competition, isolated from the archived wagering system."""
import calendar
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from apps.liga.models import LigaTemporada, LigaDivisao, LigaDivisaoConfig, LigaGrupo, LigaGrupoMembro, LigaMembroAtual
from apps.catalog.profiles import selected_matches
from apps.sofascore.live_overlay import match_header
from apps.sofascore.transform import regular_goals
from .models import CommunityRound, CommunityFixture, CommunityEntry


@transaction.atomic
def monthly_season(month):
    try:
        year, number = map(int, month.split('-'))
        start = datetime(year, number, 1, tzinfo=ZoneInfo('America/Sao_Paulo'))
        end = datetime(year + (number == 12), number % 12 + 1, 1, tzinfo=start.tzinfo)
    except (ValueError, TypeError):
        raise ValidationError('Informe o mês no formato AAAA-MM.')
    season, _ = LigaTemporada.objects.get_or_create(numero=year * 100 + number,
        defaults=dict(is_honorific=True, data_inicio=start, data_fim=end, duracao_dias=calendar.monthrange(year, number)[1]))
    if not season.is_honorific or season.status != 'ativa':
        raise ValidationError('Esse mês já está encerrado ou pertence ao formato anterior.')
    return season


def locked(fixture):
    return (timezone.now() >= min(fixture.lock_at, fixture.match.date)
            or match_header(fixture.match).get('status', {}).get('type') != 'notstarted')


@transaction.atomic
def publish_round(*, title, month, match_ids, published=False, instance=None):
    season = monthly_season(month)
    LigaTemporada.objects.select_for_update().get(pk=season.pk)
    games = list(selected_matches().filter(pk__in=match_ids))
    if not 1 <= len(games) <= 20 or len(games) != len(set(match_ids)):
        raise ValidationError('Selecione de 1 a 20 jogos válidos do catálogo ativo.')
    repeated = CommunityFixture.objects.filter(round__season=season, match__in=games)
    if instance:
        repeated = repeated.exclude(round=instance)
    if repeated.exists():
        raise ValidationError('Um jogo só pode pontuar uma vez no mesmo mês.')
    if any(game.date < season.data_inicio or game.date >= season.data_fim or game.date <= timezone.now()
           or game.status != 'scheduled' or not game.home_team_id or not game.away_team_id or getattr(game, 'kickoff_tbc', False)
           or match_header(game).get('status', {}).get('type') != 'notstarted' for game in games):
        raise ValidationError('Todos os jogos devem ter início confirmado, futuro e dentro do mês selecionado.')
    if instance:
        instance = CommunityRound.objects.select_for_update().get(pk=instance.pk)
        if instance.published or CommunityEntry.objects.filter(fixture__round=instance).exists():
            raise ValidationError('Uma rodada publicada não pode ser alterada.')
        instance.fixtures.all().delete()
        instance.title, instance.season, instance.published = title, season, published
        instance.save()
    else:
        instance = CommunityRound.objects.create(title=title, season=season, published=published)
    CommunityFixture.objects.bulk_create([CommunityFixture(round=instance, match=game, lock_at=game.date) for game in games])
    return instance


def membership(user, season):
    # Caller holds the season lock: serializes allocation even with NULL geographical scopes.
    current = LigaMembroAtual.objects.select_related('divisao', 'grupo__temporada').filter(user=user).first()
    division = current.divisao if current and (not current.grupo_id or current.grupo.temporada.is_honorific) else None
    if division is None:
        division = LigaDivisao.objects.filter(nivel='bairro').order_by('ordem').first()
    if division is None:
        division = LigaDivisao.objects.create(nivel='bairro', codigo='recreativa-inicial', nome='Divisão de entrada', ordem=1)
        LigaDivisaoConfig.objects.get_or_create(divisao=division)
    # No address is required to participate. Regions remain optional, profile-controlled.
    profile = getattr(user, 'profile', None)
    if profile and profile.is_bot:
        raise ValidationError('Contas de demonstração não participam da Liga recreativa.')
    geography = {field: getattr(profile, field, None) for field in ('geo_bairro', 'geo_cidade', 'geo_regional', 'geo_estado', 'geo_pais')}
    existing = LigaGrupoMembro.objects.filter(grupo__temporada=season, user=user).first()
    if existing:
        return existing
    LigaDivisaoConfig.objects.get_or_create(divisao=division)
    groups = list(LigaGrupo.objects.filter(temporada=season, divisao=division, **geography).order_by('grupo_numero'))
    group = next((g for g in groups if g.membros.count() < division.config.max_participantes_por_grupo), None)
    if group is None:
        group = LigaGrupo.objects.create(temporada=season, divisao=division, grupo_numero=max((g.grupo_numero for g in groups), default=0)+1, **geography)
    member, _ = LigaGrupoMembro.objects.get_or_create(grupo=group, user=user)
    LigaMembroAtual.objects.update_or_create(user=user, defaults=dict(divisao=division, grupo=group, **geography))
    return member


@transaction.atomic
def submit(user, fixture_id, home, away):
    fixture = CommunityFixture.objects.select_related('round__season', 'match').get(pk=fixture_id)
    season = LigaTemporada.objects.select_for_update().get(pk=fixture.round.season_id)
    CommunityFixture.objects.select_for_update().get(pk=fixture.pk)
    if not fixture.round.published or season.status != 'ativa' or locked(fixture):
        raise ValidationError('O prazo deste jogo já encerrou ou a rodada não está aberta.')
    membership(user, season)
    return CommunityEntry.objects.update_or_create(user=user, fixture=fixture,
               defaults=dict(home_score=home, away_score=away))[0]


def result_points(home, away, real_home, real_away):
    if (home, away) == (real_home, real_away):
        return 5
    sign = lambda value: (value > 0) - (value < 0)
    return 3 if sign(home-away) == sign(real_home-real_away) else 0


@transaction.atomic
def reconcile(season):
    season = LigaTemporada.objects.select_for_update().get(pk=season.pk)
    if not season.is_honorific or season.status != 'ativa':
        return
    entries = CommunityEntry.objects.filter(fixture__round__season=season).select_related('fixture__match')
    headers = {}
    totals = defaultdict(lambda: dict(pontos=0, vitorias=0, derrotas=0, total_previsoes=0))
    for entry in entries:
        game = entry.fixture.match
        if game.pk not in headers:
            headers[game.pk] = match_header(game)
        event = headers[game.pk]
        hg, ag = regular_goals(event.get('homeScore')), regular_goals(event.get('awayScore'))
        verified = (event.get('status', {}).get('type') == 'finished' and hg is not None and ag is not None
                    and (game.source_coverage or {}).get('result_verified') is not False)
        points = result_points(entry.home_score, entry.away_score, hg, ag) if verified else None
        key = f'{hg}:{ag}' if verified else ''
        if entry.points != points or entry.result_key != key:
            entry.points, entry.result_key = points, key
            entry.save(update_fields=['points', 'result_key'])
        if points is not None:
            total = totals[entry.user_id]
            total['pontos'] += points
            total['vitorias'] += int(points >= 3)
            total['derrotas'] += int(points == 0)
            total['total_previsoes'] += 1
    for member in LigaGrupoMembro.objects.filter(grupo__temporada=season):
        LigaGrupoMembro.objects.filter(pk=member.pk).update(**totals[member.user_id])


def leaderboard(season, round_id=None, city=None, state=None, group=None):
    entries = CommunityEntry.objects.filter(fixture__round__season=season).select_related('user__profile')
    if round_id:
        entries = entries.filter(fixture__round_id=round_id)
    if city:
        entries = entries.filter(user__profile__geo_cidade_id=city)
    if state:
        entries = entries.filter(user__profile__geo_estado_id=state)
    if group:
        entries = entries.filter(user_id__in=LigaGrupoMembro.objects.filter(grupo_id=group, grupo__temporada=season).values('user_id'))
    totals = {}
    for entry in entries:
        profile = getattr(entry.user, 'profile', None)
        row = totals.setdefault(entry.user_id, dict(user_id=str(entry.user_id), name=(profile.username if profile else 'Participante'), points=0, exact=0, correct=0, settled=0))
        if entry.points is not None:
            row['points'] += entry.points
            row['exact'] += int(entry.points == 5)
            row['correct'] += int(entry.points >= 3)
            row['settled'] += 1
    rows = sorted(totals.values(), key=lambda row: (-row['points'], -row['exact'], -row['correct'], row['name']))
    last = None
    for position, row in enumerate(rows, 1):
        key = (row['points'], row['exact'], row['correct'])
        row['position'] = position if key != last else rows[position-2]['position']
        last = key
    return rows


@transaction.atomic
def close_season(season):
    season = LigaTemporada.objects.select_for_update().get(pk=season.pk)
    if not season.is_honorific or season.status != 'ativa' or timezone.now() < season.data_fim:
        raise ValidationError('Só é possível encerrar o mês após seu término.')
    reconcile(season)
    fixtures = CommunityFixture.objects.filter(round__season=season, round__published=True).select_related('match')
    if not fixtures.exists() or any(match_header(f.match).get('status', {}).get('type') not in ('finished', 'canceled') for f in fixtures):
        raise ValidationError('Há jogos sem resultado final. Resolva os adiamentos antes de encerrar.')
    from apps.liga.models import LigaTitulo, LigaHistoricoMovimentacao
    from apps.liga.services import _divisao_acima, _divisao_abaixo
    processed = 0
    for group in season.grupos.select_related('divisao__config'):
        rows = leaderboard(season, group=group.pk)
        size = len(rows)
        above, below = _divisao_acima(group.divisao), _divisao_abaixo(group.divisao)
        promote, drop = group.divisao.config.vagas_promocao, group.divisao.config.vagas_rebaixamento
        for row in rows:
            rank = row['position']
            tied_end = rank + sum(r['position'] == rank for r in rows) - 1
            # Whole tied bands must fit the qualification zone; no random draws.
            promotion = above is not None and tied_end <= promote
            relegation = below is not None and rank > size-drop and not promotion
            destination = above if promotion else below if relegation else group.divisao
            result = 'promovido' if promotion else 'rebaixado' if relegation else 'mantido'
            LigaGrupoMembro.objects.filter(grupo=group, user_id=row['user_id']).update(posicao=rank, resultado=result)
            LigaMembroAtual.objects.filter(user_id=row['user_id']).update(divisao=destination, grupo=None, ultimo_pontos=row['points'])
            if promotion or relegation:
                LigaHistoricoMovimentacao.objects.create(user_id=row['user_id'], temporada=season, tipo=result,
                    divisao_origem=group.divisao, divisao_destino=destination, grupo_origem=group, posicao_final_origem=rank)
            if rank <= 3:
                LigaTitulo.objects.get_or_create(user_id=row['user_id'], temporada=season, grupo=group,
                    defaults={'divisao': group.divisao, 'tipo': {1: 'campeao', 2: 'vice', 3: 'terceiro'}[rank]})
        group.status = 'encerrado'
        group.save(update_fields=['status'])
        processed += 1
    season.status = 'encerrada'
    season.save(update_fields=['status'])
    return {'grupos_processados': processed, 'recompensas': 0}
