from rest_framework import serializers

from .models import TrackedLeague
from .public_pages import Unavailable, validate_url


class TrackedLeagueSerializer(serializers.ModelSerializer):
    logo = serializers.SerializerMethodField()
    competition_format = serializers.SerializerMethodField()
    mixed_projection = serializers.SerializerMethodField()

    def get_mixed_projection(self, obj):
        from .tournament_forecast import profile_for
        return profile_for(obj) is not None

    def get_competition_format(self, obj):
        from apps.catalog.models import Competition, Season
        if not hasattr(self, '_formats'):
            self._formats = (dict(Season.objects.exclude(sofascore_id=None).values_list('sofascore_id', 'format')),
                             dict(Competition.objects.exclude(sofascore_id=None).values_list('sofascore_id', 'format')))
        seasons, competitions = self._formats
        return seasons.get(obj.season_id) or competitions.get(obj.tournament_id)

    def get_logo(self, obj):
        from .client import tournament_logo_url
        return tournament_logo_url(obj.tournament_id)
    class Meta:
        model = TrackedLeague
        fields = [
            "id", "tournament_id", "season_id", "season_label",
            "name", "country", "logo", "slug", "is_active", "sort_order", "created_at",
            "source_url", "sync_enabled", "sync_interval_minutes", "sync_daily_time", "next_sync_at", "competition_format", "mixed_projection",
        ]
        # name/country/season_label vêm do Sofascore na criação (ver views.py); só são
        # aceitos do cliente no cadastro MANUAL (quando o Sofascore está bloqueando a busca).
        read_only_fields = ["id", "logo", "created_at", "next_sync_at"]
        extra_kwargs = {"slug": {"required": False}}

    def validate_slug(self, value):
        qs = TrackedLeague.objects.filter(slug=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe uma liga com este slug.")
        return value

    def validate_source_url(self, value):
        if not value:
            return value
        try:
            url = validate_url(value)
        except (Unavailable, ValueError) as exc:
            raise serializers.ValidationError(str(exc)) from exc
        if "/tournament/" not in url:
            raise serializers.ValidationError("Informe a página do campeonato.")
        return url

    def validate_sync_interval_minutes(self, value):
        if value < 5 or value > 10080:
            raise serializers.ValidationError("Use um intervalo entre 5 e 10080 minutos.")
        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if self.instance and any(attrs.get(k, getattr(self.instance, k)) != getattr(self.instance, k) for k in ("tournament_id", "season_id")):
            raise serializers.ValidationError("Cadastre outra temporada para mudar campeonato ou temporada.")
        url = attrs.get("source_url", self.instance.source_url if self.instance else "")
        tid = attrs.get("tournament_id", self.instance.tournament_id if self.instance else None)
        if url and url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1] != str(tid):
            raise serializers.ValidationError({"source_url": "O link não corresponde ao ID do campeonato."})
        return attrs
