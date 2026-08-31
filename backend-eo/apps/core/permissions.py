"""
Classes de permissão reutilizadas por vários apps.

No projeto original (Supabase/Postgres), o controle de acesso era feito via
RLS (Row Level Security): políticas SQL que o próprio banco aplica em toda
consulta, dizendo quem pode ver/inserir/editar/apagar cada linha. O padrão
dominante encontrado em quase todas as tabelas era:

    - SELECT (leitura): liberado para todo mundo, autenticado ou não;
    - INSERT/UPDATE/DELETE (escrita): só para quem está na tabela `admins`
      (checado pela função SQL `is_admin()`);
    - exceção pontual em algumas tabelas "do usuário" (perfil, diário de
      apostas, palpites públicos, bolões criados por assinantes Premium):
      o próprio dono também pode escrever nos seus registros.

No Django REST Framework não existe RLS no banco — o controle de acesso é
feito na camada da aplicação, através de "classes de permissão" que o DRF
consulta antes de processar cada requisição. As classes abaixo reproduzem
exatamente esses dois padrões, para serem reaproveitadas em qualquer
ViewSet do projeto em vez de reescrever a mesma lógica em cada app.

Decisão de design: em vez de recriar a tabela `admins` + função `is_admin()`,
usamos o conceito nativo do Django `request.user.is_staff` (marcado como
`True` para o usuário no admin, ou nas migrações/seed). Isso é mais
idiomático em Django e evita manter uma segunda fonte de verdade para "quem é
administrador".
"""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsStaffOrReadOnly(BasePermission):
    """
    Qualquer pessoa pode fazer requisições de leitura (GET/HEAD/OPTIONS —
    os chamados "métodos seguros", que por definição não alteram dados).

    Requisições de escrita (POST/PUT/PATCH/DELETE) só são permitidas para
    usuários autenticados com `is_staff=True` (equivalente ao `is_admin()`
    do projeto original).

    Uso: `permission_classes = [IsStaffOrReadOnly]` em qualquer ViewSet cujo
    modelo seja "conteúdo público, editado só pela equipe" — é o caso da
    maioria dos models de catálogo (times, jogadores, competições, odds...).
    """

    def has_permission(self, request, view):
        # SAFE_METHODS = ('GET', 'HEAD', 'OPTIONS'). Se o método é seguro,
        # libera geral — nem precisa estar autenticado.
        if request.method in SAFE_METHODS:
            return True
        # Qualquer outro método (escrita) exige usuário logado E marcado
        # como staff. `request.user` é `AnonymousUser` para quem não está
        # autenticado, e `AnonymousUser.is_staff` é sempre `False` — então
        # a checagem já cobre o caso de requisição sem token.
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)


class IsOwnerOrStaff(BasePermission):
    """
    Permissão a nível de OBJETO (o DRF chama `has_object_permission` depois
    de já ter carregado o registro específico, então aqui já sabemos qual
    linha está sendo acessada — diferente de `has_permission`, que roda
    antes, sem saber qual objeto).

    Leitura: liberada pra todo mundo (mesmo padrão de `IsStaffOrReadOnly`).
    Escrita: liberada para o "dono" do registro (comparando
    `obj.<owner_field>` com o usuário autenticado) OU para staff.

    Uso: `permission_classes = [IsOwnerOrStaff]` combinado com o atributo de
    classe `owner_field` no ViewSet (nome do campo do model que aponta para
    o dono; o padrão é `"user"`). Exemplo: um diário de apostas onde cada
    usuário só pode editar as próprias entradas, mas um admin pode mexer em
    qualquer uma (para moderação/suporte).
    """

    #: nome do atributo do model que guarda o FK para o usuário dono do
    #: registro. Sobrescreva na view via `owner_field = "criado_por"` etc.
    owner_field_default = "user"

    def has_permission(self, request, view):
        # Leitura sempre liberada; escrita exige, no mínimo, estar logado
        # (a checagem fina de "é o dono mesmo?" só é possível objeto a
        # objeto, em has_object_permission).
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_staff:
            return True
        owner_field = getattr(view, "owner_field", self.owner_field_default)
        owner = getattr(obj, owner_field, None)
        return owner == request.user


class IsAuthenticatedReadStaffWrite(BasePermission):
    """
    Leitura liberada para qualquer usuário AUTENTICADO (mas não anônimo —
    diferente de `IsStaffOrReadOnly`, aqui nem GET é público). Escrita só
    para staff.

    Réplica do padrão usado em algumas tabelas "de ferramenta interna" do
    projeto original (`simulated_bets`, `prediction_market_mapping`):
    liberadas para qualquer usuário logado consultar (não são segredo, mas
    também não fazem sentido para quem nem tem conta), com edição
    restrita à equipe.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_staff


class IsStaffOnly(BasePermission):
    """
    Nem leitura pública: exige `is_staff=True` para QUALQUER operação
    (inclusive GET). Reservado a dados internos/administrativos que não
    fazem sentido expor publicamente (ex.: configurações do motor de
    previsão, filas de análise interna).
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_staff)
