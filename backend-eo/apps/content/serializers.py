from rest_framework import serializers

from .models import Article, Author, SavedPost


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

    class Meta:
        model = Article
        fields = [
            "id", "slug", "title", "subtitle", "summary", "author", "author_username",
            "category", "competition", "tags", "published_at", "read_time",
            "featured", "status", "image",
        ]


class ArticleDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Article
        fields = "__all__"
        read_only_fields = ["id", "created_at"]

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
