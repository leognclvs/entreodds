import uuid
from django.conf import settings
from django.db import models


class SavedStudy(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sports_studies')
    title = models.CharField(max_length=120)
    config = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']


class SportsWatch(models.Model):
    KINDS = [('lineup', 'Escalação publicada'), ('finished', 'Partida encerrada'), ('metric', 'Métrica atingiu o limite')]
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sports_watches')
    kind = models.CharField(max_length=12, choices=KINDS)
    team = models.ForeignKey('catalog.Team', on_delete=models.CASCADE, null=True, blank=True)
    player = models.ForeignKey('catalog.Player', on_delete=models.CASCADE, null=True, blank=True)
    competition = models.ForeignKey('catalog.Competition', on_delete=models.CASCADE, null=True, blank=True)
    season = models.ForeignKey('catalog.Season', on_delete=models.CASCADE, null=True, blank=True)
    metric_key = models.CharField(max_length=80, blank=True)
    threshold = models.FloatField(null=True, blank=True)
    direction = models.CharField(max_length=5, choices=[('above', 'Pelo menos'), ('below', 'No máximo')], default='above')
    min_samples = models.PositiveSmallIntegerField(default=3)
    active = models.BooleanField(default=True)
    seen = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']


class SportsNotice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sports_notices')
    watch = models.ForeignKey(SportsWatch, on_delete=models.SET_NULL, null=True)
    dedup_key = models.CharField(max_length=200)
    title = models.CharField(max_length=200)
    body = models.TextField()
    target = models.CharField(max_length=200, default='/estudio')
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [models.UniqueConstraint(fields=['user', 'dedup_key'], name='sports_notice_user_key_unique')]


class CommunityRound(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    season = models.ForeignKey('liga.LigaTemporada', on_delete=models.PROTECT, related_name='community_rounds')
    title = models.CharField(max_length=120)
    published = models.BooleanField(default=False)
    matches = models.ManyToManyField('catalog.Match', through='CommunityFixture')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-season__numero', '-created_at']


class CommunityFixture(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    round = models.ForeignKey(CommunityRound, on_delete=models.CASCADE, related_name='fixtures')
    match = models.ForeignKey('catalog.Match', on_delete=models.PROTECT, related_name='community_fixtures')
    lock_at = models.DateTimeField()

    class Meta:
        ordering = ['lock_at']
        constraints = [models.UniqueConstraint(fields=['round', 'match'], name='community_round_match_unique')]


class CommunityEntry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='community_entries')
    fixture = models.ForeignKey(CommunityFixture, on_delete=models.PROTECT, related_name='entries')
    home_score = models.PositiveSmallIntegerField()
    away_score = models.PositiveSmallIntegerField()
    points = models.PositiveSmallIntegerField(null=True, blank=True)
    result_key = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'fixture'], name='community_entry_user_fixture_unique')]
