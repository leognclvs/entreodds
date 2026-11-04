from django.http import Http404
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOrReadOnly

from .models import Article, ArticleCategory, ArticleStatus, Author, SavedPost
from .serializers import (
    ArticleDetailSerializer,
    ArticleListSerializer,
    AuthorSerializer,
    SavedPostSerializer,
)
from .utils import slug_competicao


class AuthorViewSet(ModelViewSet):
    queryset = Author.objects.all()
    serializer_class = AuthorSerializer
    permission_classes = [IsStaffOrReadOnly]
    search_fields = ["name", "role"]


class ArticleViewSet(ModelViewSet):
    """
    Réplica das duas policies de SELECT do original: artigos `publicado`
    são públicos; rascunhos/arquivados só a staff enxerga. Usa um serializer
    diferente para list vs. retrieve (ver `get_serializer_class`) — padrão
    comum em APIs de conteúdo, para listagens não carregarem o corpo inteiro
    de cada artigo à toa.
    """

    permission_classes = [IsStaffOrReadOnly]
    lookup_field = "slug"
    search_fields = ["title", "summary", "competition"]
    filterset_fields = ["category", "status", "featured"]

    def get_queryset(self):
        qs = Article.objects.select_related("author_fk").all()
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return qs
        from apps.core.promotion_policy import promotion_db_pattern
        from django.db.models import Q
        pattern = promotion_db_pattern()
        return qs.filter(status=ArticleStatus.PUBLICADO).exclude(Q(title__iregex=pattern) | Q(summary__iregex=pattern) | Q(content__iregex=pattern))

    def get_serializer_class(self):
        if self.action == "list":
            return ArticleListSerializer
        return ArticleDetailSerializer

    @action(detail=False, methods=["get"], url_path="by-path")
    def by_path(self, request):
        """
        Resolve a URL amigável `football/{categoria}/{competicao}/{n}` (ver
        `frontend-eo/src/hooks/useArticles.ts:useArticleByPath`). `category`
        e `competition_slug` não são colunas de banco isoladas — filtramos
        por `category`+`sequence_number` (estreita bastante) e comparamos o
        slug da competição em Python, já que `competition` é texto livre.
        """
        category = request.query_params.get("category", "")
        competition_slug = request.query_params.get("competition_slug", "")
        number = request.query_params.get("number", "")

        if category not in (ArticleCategory.NOTICIA, ArticleCategory.ANALISE) or not number.isdigit():
            raise Http404

        candidatos = self.get_queryset().filter(category=category, sequence_number=int(number))
        artigo = next((a for a in candidatos if slug_competicao(a.competition) == competition_slug), None)
        if artigo is None:
            raise Http404

        serializer = ArticleDetailSerializer(artigo, context=self.get_serializer_context())
        return Response(serializer.data)


class SavedPostViewSet(ModelViewSet):
    """Cada usuário só vê/gerencia os próprios artigos salvos (nunca leitura pública)."""

    serializer_class = SavedPostSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SavedPost.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
