"""Permissões específicas do app `accounts` (além das genéricas em `apps.core.permissions`)."""

from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsSelfOrStaff(BasePermission):
    """
    Usada em `ProfileViewSet`: qualquer pessoa pode LER qualquer perfil
    (sujeito à visibilidade, checada na própria queryset da view — ver
    `views.ProfileViewSet.get_queryset`), mas só o dono do perfil (ou um
    membro da staff) pode editá-lo. Diferente de `IsOwnerOrStaff` genérica
    (`apps.core.permissions`), aqui o "dono" é o PRÓPRIO objeto (`obj.user`
    é sempre o profile.user, comparado direto ao usuário da requisição), não
    um FK de nome variável.
    """

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if request.method in SAFE_METHODS:
            return True
        return request.user.is_staff or obj.user_id == request.user.id
