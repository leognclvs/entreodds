from rest_framework.permissions import IsAuthenticated
from rest_framework.viewsets import ModelViewSet

from apps.core.permissions import IsStaffOrReadOnly

from .models import Article, ArticleStatus, Author, SavedPost
from .serializers import (
    ArticleDetailSerializer,
    ArticleListSerializer,
    AuthorSerializer,
    SavedPostSerializer,
)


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
        return qs.filter(status=ArticleStatus.PUBLICADO)

    def get_serializer_class(self):
        if self.action == "list":
            return ArticleListSerializer
        return ArticleDetailSerializer


class SavedPostViewSet(ModelViewSet):
    """Cada usuário só vê/gerencia os próprios artigos salvos (nunca leitura pública)."""

    serializer_class = SavedPostSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SavedPost.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
