from rest_framework import serializers

from .models import TrackedLeague


class TrackedLeagueSerializer(serializers.ModelSerializer):
    class Meta:
        model = TrackedLeague
        fields = [
            "id", "tournament_id", "season_id", "season_label",
            "name", "country", "logo", "slug", "is_active", "sort_order", "created_at",
        ]
        # name/country/logo/season_label vêm do Sofascore na criação (ver views.py).
        read_only_fields = ["id", "name", "country", "logo", "season_label", "created_at"]
        extra_kwargs = {"slug": {"required": False}}

    def validate_slug(self, value):
        qs = TrackedLeague.objects.filter(slug=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe uma liga com este slug.")
        return value
