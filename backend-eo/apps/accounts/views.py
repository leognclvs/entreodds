"""Views do app `accounts`."""

from django.db.models import Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStaffOnly, IsStaffOrReadOnly

from .models import InviteLink, Profile, ProfileVisibility, SiteConfig, SiteFlag
from .permissions import IsSelfOrStaff
from .serializers import (
    ChangePasswordSerializer,
    DefinirOrigemGeograficaSerializer,
    InviteLinkSerializer,
    InviteValidoSerializer,
    ProfileSerializer,
    RegisterSerializer,
    SiteConfigSerializer,
    SiteFlagSerializer,
)


class RegisterView(generics.CreateAPIView):
    """
    POST /api/accounts/register/ — cadastro público de novo usuário.

    `AllowAny`: precisa estar acessível SEM autenticação (óbvio — quem está
    se cadastrando ainda não tem conta). Toda a regra de negócio (gate de
    convite, geração de username, criação do Profile) fica em
    `services.register_user`; esta view só faz a ponte HTTP ↔ serviço.
    """

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        # Não devolvemos tokens de acesso aqui de propósito: o cliente deve
        # chamar /api/auth/token/ (SimpleJWT) logo em seguida com o
        # email/senha recém-criados, mantendo um único caminho de login em
        # todo o sistema (em vez de duplicar a lógica de emissão de token
        # aqui também).
        return Response(
            {"id": str(user.id), "email": user.email, "username": user.profile.username},
            status=status.HTTP_201_CREATED,
        )


class MeView(APIView):
    """
    GET /api/accounts/me/ — atalho para o usuário autenticado consultar o
    próprio perfil sem precisar saber o próprio `username`/id de antemão
    (útil logo após o login, para popular a UI).
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ProfileSerializer  # só para o schema OpenAPI (drf-spectacular) — a view não é genérica

    def get(self, request):
        profile, _created = Profile.objects.get_or_create(
            user=request.user,
            defaults={"username": f"user-{request.user.id.hex[:8]}"},
        )
        return Response(ProfileSerializer(profile).data)


class ChangePasswordView(APIView):
    """
    POST /api/accounts/change-password/ — troca a senha do usuário
    autenticado, exigindo a senha atual (ver `ChangePasswordSerializer`).
    """

    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Senha atualizada com sucesso."})


class ProfileViewSet(viewsets.ModelViewSet):
    """
    CRUD de perfis públicos. A LEITURA respeita `visibility`:
    - `public`: qualquer um (mesmo anônimo) vê;
    - `members`: só usuários autenticados veem;
    - `private`: só o próprio dono (ou staff) vê;
    o próprio dono e a staff sempre veem qualquer perfil, independente da
    visibilidade escolhida (senão o próprio usuário ficaria incapaz de ver o
    próprio perfil "privado").
    """

    serializer_class = ProfileSerializer
    permission_classes = [IsSelfOrStaff]
    lookup_field = "username"
    search_fields = ["username", "name"]
    filterset_fields = ["user"]

    def get_queryset(self):
        qs = Profile.objects.select_related("user").all()
        user = self.request.user
        if user.is_authenticated and user.is_staff:
            return qs
        if user.is_authenticated:
            return qs.filter(
                Q(visibility=ProfileVisibility.PUBLIC)
                | Q(visibility=ProfileVisibility.MEMBERS)
                | Q(user=user)
            )
        return qs.filter(visibility=ProfileVisibility.PUBLIC)

    def get_object(self):
        # Sobrescrito para permitir também `/profiles/me/` como atalho —
        # sem isso, o DRF tentaria buscar um Profile cujo username é
        # literalmente a string "me".
        lookup_value = self.kwargs[self.lookup_url_kwarg or self.lookup_field]
        if lookup_value == "me":
            self.check_permissions(self.request)
            obj = self.request.user.profile
            self.check_object_permissions(self.request, obj)
            return obj
        return super().get_object()

    def perform_update(self, serializer):
        # Só o próprio dono (checado por `IsSelfOrStaff.has_object_permission`,
        # já executado antes de chegar aqui) pode alterar; não há regra
        # extra necessária no momento de salvar.
        serializer.save()

    @action(detail=True, methods=["post"], url_path="definir-origem", permission_classes=[IsAuthenticated])
    def definir_origem(self, request, username=None):
        """
        POST /api/accounts/profiles/{username}/definir-origem/
        Body: {"bairro_id": "<uuid>"}

        Define a origem geográfica permanente do PRÓPRIO usuário autenticado
        (não é possível definir a origem de outra pessoa, nem mesmo como
        staff — replicando `auth.uid() = id` do RPC original, que sempre
        operava sobre o chamador). Falha com 400 se a origem já foi definida
        antes (imutabilidade) ou se o bairro enviado pertence a uma
        hierarquia inativa.
        """
        profile = request.user.profile
        if profile.username != username and not request.user.is_staff:
            return Response(
                {"detail": "Só é possível definir a própria origem geográfica."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = DefinirOrigemGeograficaSerializer(data=request.data, context={"profile": profile})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ProfileSerializer(profile).data)


class InviteLinkViewSet(viewsets.ModelViewSet):
    """
    CRUD de convites — restrito à staff (`IsStaffOnly`: nem a LEITURA é
    pública aqui, diferente do padrão "leitura pública" da maioria dos
    outros ViewSets, porque listar todos os códigos de convite existentes
    seria um vazamento de informação sensível).
    """

    queryset = InviteLink.objects.select_related("created_by").all()
    serializer_class = InviteLinkSerializer
    permission_classes = [IsStaffOnly]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class ValidateInviteCodeView(APIView):
    """
    GET /api/accounts/invite-links/validate/?code=XXXX

    Único endpoint de convite acessível sem autenticação: devolve só um
    booleano (`{"valid": true/false}`), nunca os dados do convite em si —
    réplica exata do contrato de `validate_invite_code()` no original
    (`SECURITY DEFINER`, liberada para `anon`, mas só retorna um boolean).
    Usado pela tela de cadastro para validar o código ANTES de mostrar o
    formulário completo.
    """

    permission_classes = [AllowAny]
    serializer_class = InviteValidoSerializer

    def get(self, request):
        code = request.query_params.get("code", "")
        invite = InviteLink.objects.filter(code=code).first()
        valid = invite is not None and invite.esta_valido()
        return Response({"valid": valid})


class SiteConfigView(APIView):
    """
    GET  /api/accounts/site-config/ — pública (qualquer um lê a config do site).
    PATCH /api/accounts/site-config/ — só staff (equivalente a
    `admin_update_site_config` no original).

    Não é um ViewSet porque `SiteConfig` é um singleton (sempre a MESMA
    linha, id=1) — não faz sentido oferecer list/create/delete para um
    recurso do qual só existe (e só pode existir) uma instância.
    """

    serializer_class = SiteConfigSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsStaffOnly()]

    def get(self, request):
        return Response(SiteConfigSerializer(SiteConfig.carregar()).data)

    def patch(self, request):
        instance = SiteConfig.carregar()
        serializer = SiteConfigSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class SiteFlagViewSet(viewsets.ModelViewSet):
    """Flags booleanas simples — leitura pública, escrita só staff (mesmo padrão de `geo`)."""

    queryset = SiteFlag.objects.all()
    serializer_class = SiteFlagSerializer
    permission_classes = [IsStaffOrReadOnly]
    lookup_field = "key"
