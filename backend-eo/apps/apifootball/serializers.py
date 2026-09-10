from rest_framework import serializers

from .models import TrackedLeague


class TrackedLeagueSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrackedLeague
        fields = [
            "id", "api_league_id", "season", "name", "country", "logo",
            "slug", "is_active", "sort_order", "created_at",
        ]
        # name/country/logo vêm da api-football na criação (ver views.py), não do cliente.
        read_only_fields = ["id", "name", "country", "logo", "created_at"]

    def validate_slug(self, value):
        qs = TrackedLeague.objects.filter(slug=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe uma liga com este slug.")
        return value
