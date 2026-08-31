"""
Gerenciador (`Manager`) customizado do model `User`.

Todo model Django tem um "manager" (acessível como `User.objects`), que é
quem sabe construir queries (`User.objects.filter(...)`, `.all()`, etc.) e
também é o responsável por criar novas instâncias de forma centralizada. O
Django precisa que um model de usuário customizado (que não herda de
`django.contrib.auth.models.User`) implemente seu próprio manager com dois
métodos específicos, `create_user` e `create_superuser` — são eles que os
comandos `createsuperuser` e qualquer fluxo de cadastro chamam por baixo dos
panos, então a lógica de "como nasce um usuário" fica centralizada aqui em
vez de espalhada pelo código.
"""

from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """
    Substitui o manager padrão do Django (que espera um campo `username`)
    por um adaptado ao nosso `User`, que usa `email` como identificador de
    login (`USERNAME_FIELD = "email"`, definido em `models.User`) — réplica
    do comportamento do Supabase Auth original, que também autentica por
    email.
    """

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        """
        Cria e salva um usuário comum (não-administrador).

        `password=None` é aceito de propósito: permite criar um usuário
        "sem senha utilizável" (por exemplo, um bot da Liga — ver
        `apps.liga` — que nunca faz login de verdade, só existe pra
        preencher grupos vazios). Nesse caso, `set_unusable_password()`
        grava um hash que nenhuma senha real jamais vai bater, então o
        login por senha fica permanentemente bloqueado para esse usuário.
        """
        if not email:
            raise ValueError("O usuário precisa de um endereço de email.")

        # normalize_email() só normaliza a PARTE DEPOIS do "@" para
        # minúsculas (domínio), preservando a caixa da parte local — é o
        # comportamento padrão recomendado pelo próprio Django.
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)

        if password:
            # set_password() nunca guarda a senha em texto puro — ela é
            # transformada por um algoritmo de hash (PBKDF2 por padrão no
            # Django) antes de ir para o banco, então nem um vazamento do
            # banco de dados exporia as senhas originais dos usuários.
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        """
        Usado pelo comando `python manage.py createsuperuser`. Um
        superusuário tem `is_staff=True` (pode logar no /admin/ e é tratado
        como "administrador" por toda a API — ver `apps.core.permissions`) e
        `is_superuser=True` (ignora qualquer checagem de permissão granular
        do Django, sempre pode tudo).
        """
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superusuário precisa ter is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusuário precisa ter is_superuser=True.")

        return self.create_user(email, password, **extra_fields)
