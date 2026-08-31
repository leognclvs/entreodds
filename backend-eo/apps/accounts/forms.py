"""
Formulários de "criar usuário"/"editar usuário" do admin, customizados para
o nosso `User` (que não tem campo `username`).

Por que isso é necessário: os formulários padrão do Django
(`django.contrib.auth.forms.UserCreationForm`/`UserChangeForm`, e as
versões do Unfold que só reestilizam esses mesmos formulários) têm
`Meta.fields = ("username",)` HARDCODED no código-fonte do próprio Django —
eles não descobrem sozinhos qual é o `USERNAME_FIELD` do model. Sem esta
sobrescrita, a tela "Adicionar usuário" do admin quebra com
`FieldError: Unknown field(s) (username) specified for User`, porque o
Django tenta montar um formulário em cima de um campo que não existe no
nosso model.

A correção é simples: herdar dos formulários do Unfold (para manter os
campos de senha com o visual novo) e trocar só `Meta.fields` de
`("username",)` para `("email",)` — todo o resto (validação de senha,
widgets, etc.) continua herdado sem mudança.
"""

from unfold.forms import UserChangeForm as UnfoldUserChangeForm
from unfold.forms import UserCreationForm as UnfoldUserCreationForm

from .models import User


class UserCreationForm(UnfoldUserCreationForm):
    class Meta(UnfoldUserCreationForm.Meta):
        model = User
        fields = ("email",)


class UserChangeForm(UnfoldUserChangeForm):
    class Meta(UnfoldUserChangeForm.Meta):
        model = User
        fields = "__all__"
