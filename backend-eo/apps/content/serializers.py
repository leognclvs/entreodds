from rest_framework import serializers

from .models import Article, Author, SavedPost
from .utils import slug_competicao


class AuthorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Author
        fields = [
            "id", "name", "role", "bio", "avatar", "twitter", "linkedin",
            "instagram", "github", "website", "email", "status", "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ArticleListSerializer(serializers.ModelSerializer):
    """
    Versão "enxuta" usada em listagens (`/articles/`) — omite os campos
    grandes de corpo/análise (`content`, `metrics`, `game_projection`...)
    para a resposta não ficar pesada quando o cliente só precisa mostrar
    cards. O detalhe completo vive em `ArticleDetailSerializer`.
    """

    author_username = serializers.CharField(source="author_fk.name", read_only=True, default=None)
    competition_slug = serializers.SerializerMethodField()

    class Meta:
        model = Article
        fields = [
            "id", "slug", "title", "subtitle", "summary", "author", "author_username",
            "category", "competition", "competition_slug", "sequence_number", "tags", "published_at", "read_time",
            "featured", "status", "image", "is_premium",
        ]

    def get_competition_slug(self, obj) -> str:
        return slug_competicao(obj.competition)


class ArticleDetailSerializer(serializers.ModelSerializer):
    # `fields = "__all__"` inclui automaticamente campos declarados na classe
    # (não só os do model) — ver `ModelSerializer.get_default_field_names`.
    competition_slug = serializers.SerializerMethodField()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        from apps.billing.services import premium_feature
        request = self.context.get('request')
        allowed = not instance.is_premium or bool(request and premium_feature(request.user, 'premium_editorial'))
        data['has_access'] = allowed
        if not allowed:
            for field in ('content', 'metrics', 'game_projection', 'tactical_notes', 'recent_form', 'market_analysis', 'confidence_level'):
                data[field] = '' if field == 'content' else None
        return data

    def validate(self, attrs):
        from apps.core.promotion_policy import validate_no_betting_promotion
        for field in ('title', 'subtitle', 'summary', 'content', 'market_analysis'):
            validate_no_betting_promotion(attrs.get(field))
        return attrs

    class Meta:
        model = Article
        fields = "__all__"
        read_only_fields = ["id", "created_at", "sequence_number"]

    def get_competition_slug(self, obj) -> str:
        return slug_competicao(obj.competition)

    def validate_tags(self, value):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise serializers.ValidationError("tags deve ser uma lista de strings.")
        return value

    def validate_teams(self, value):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise serializers.ValidationError("teams deve ser uma lista de strings.")
        return value


class SavedPostSerializer(serializers.ModelSerializer):
    class Meta:
        model = SavedPost
        fields = ["id", "user", "article_slug", "article_title", "article_image_url", "saved_at"]
        read_only_fields = ["id", "user", "saved_at"]
