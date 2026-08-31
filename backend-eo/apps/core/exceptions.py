"""
Exception handler global do Django REST Framework.

Por que existe: várias funções de `services.py` espalhadas pelo projeto
(`apps.accounts`, `apps.billing`, `apps.boloes`, `apps.calculators`...)
levantam `django.core.exceptions.ValidationError` para sinalizar uma regra
de negócio violada (ex.: "Fichas insuficientes.", "Este bolão não está
ativo."). Isso é idiomático em código Django "puro" (é a exceção que
`Model.full_clean()`/formulários usam), mas o DRF só converte
AUTOMATICAMENTE em resposta 400 as exceções da FAMÍLIA dele
(`rest_framework.exceptions.APIException`, incluindo
`rest_framework.exceptions.ValidationError`) — uma `django.core.exceptions.
ValidationError` levantada de dentro de um `serializer.save()`/de uma view
não é reconhecida por `handle_exception()` e sobe como erro não tratado,
virando 500 em vez do 400 com mensagem clara que deveria ser.

Em vez de caçar e envolver em try/except cada uma dessas dezenas de pontos
(um a cada `services.py` novo que alguém escrever do mesmo jeito no
futuro), plugamos UMA VEZ aqui: qualquer `django.core.exceptions.
ValidationError` que escape até o handler de exceção do DRF é convertida
para a `ValidationError` do DRF antes do processamento padrão continuar.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.views import exception_handler as drf_exception_handler


def exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        # `message_dict` existe quando a ValidationError foi construída a partir de um dict
        # {campo: [erros]} (comum em Model.clean()); caso contrário, `messages` é sempre uma
        # lista de strings — cobre tanto `ValidationError("um erro")` quanto `ValidationError({
        # "campo": "erro"})`, os dois estilos usados nos services.py deste projeto.
        detail = exc.message_dict if hasattr(exc, "message_dict") and exc.message_dict else exc.messages
        exc = DRFValidationError(detail)
    return drf_exception_handler(exc, context)
