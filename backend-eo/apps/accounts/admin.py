from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from unfold.admin import ModelAdmin

from .forms import UserChangeForm, UserCreationForm
from .models import InviteLink, Profile, SiteConfig, SiteFlag, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin, ModelAdmin):
    """
    Combina o `UserAdmin` do Django (que já sabe lidar com senha com hash,
    grupos/permissões) com o `ModelAdmin` do Unfold (visual novo) — ordem
    de herança importa aqui: `DjangoUserAdmin` primeiro, para seus métodos
    (`get_form`, `save_model`...) terem prioridade sobre os do Unfold.

    `form`/`add_form` apontam para os formulários customizados em
    `forms.py`, que corrigem o formulário padrão do Django assumir um campo
    `username` que este model não tem (ver a docstring de `forms.py`).
    """

    model = User
    form = UserChangeForm
    add_form = UserCreationForm

    ordering = ["-date_joined"]
    list_display = ["email", "plano_atual", "is_staff", "is_active", "date_joined", "last_login"]
    list_filter = ["is_staff", "is_active"]
    search_fields = ["email", "profile__username", "profile__name"]

    @admin.display(description="Plano")
    def plano_atual(self, obj):
        # Junta a assinatura ativa/trial (se houver) na listagem de usuários
        # — sem isso, staff tinha que abrir `SubscriptionAdmin` à parte e
        # buscar pelo email pra saber o plano de alguém (equivalente ao
        # `AdminUsuarios.tsx`/`getAllUsers()` do original, que já vinha com
        # o plano embutido na mesma linha).
        from apps.billing.models import Subscription, SubscriptionStatus

        assinatura = (
            Subscription.objects.filter(user=obj, status__in=[SubscriptionStatus.ACTIVE, SubscriptionStatus.TRIAL])
            .select_related("plan")
            .first()
        )
        return assinatura.plan.name if assinatura else "Gratuito"
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Permissões", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Datas", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2", "is_staff", "is_active")}),
    )
    readonly_fields = ["date_joined", "last_login"]


@admin.register(Profile)
class ProfileAdmin(ModelAdmin):
    list_display = ["username", "name", "visibility", "is_bot", "created_at"]
    list_filter = ["visibility", "is_bot"]
    search_fields = ["username", "name", "user__email"]


@admin.register(InviteLink)
class InviteLinkAdmin(ModelAdmin):
    list_display = ["code", "label", "active", "uses_count", "max_uses", "expires_at"]
    list_filter = ["active"]
    search_fields = ["code", "label"]
    readonly_fields = ["uses_count"]


@admin.register(SiteConfig)
class SiteConfigAdmin(ModelAdmin):
    list_display = ["id", "updated_at"]

    def has_add_permission(self, request):
        # Impede criar uma segunda linha pelo admin — reforça o padrão
        # singleton também na interface administrativa (o método save() do
        # model já impede a nível de banco, isso é só UX).
        return not SiteConfig.objects.exists()


@admin.register(SiteFlag)
class SiteFlagAdmin(ModelAdmin):
    list_display = ["key", "value"]
