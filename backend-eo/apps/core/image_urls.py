"""
Baixa uma imagem a partir de uma URL externa e devolve como `ContentFile`,
pronto pra atribuir a um `ImageField` (`competition.logo = baixar_imagem_de_url(url)`).

Feito no BACKEND (não no navegador) de propósito: buscar a URL a partir do
navegador do admin esbarraria em CORS na maioria dos hosts de imagem (a
resposta não viria com `Access-Control-Allow-Origin`, e o `fetch()` do
frontend falharia silenciosamente); servidor-a-servidor não tem essa
restrição. Usado por `logo-from-url`/`photo-from-url` em
`apps.catalog.views` (Competição/Time/Jogador).
"""

import mimetypes
from urllib.parse import urlparse

import requests
from django.core.files.base import ContentFile

TAMANHO_MAXIMO_BYTES = 8 * 1024 * 1024  # 8MB — generoso pra um logo/foto, curto o bastante pra não segurar a request por muito tempo.
TIMEOUT_SEGUNDOS = 10


class ImagemUrlInvalida(Exception):
    """Erro amigável — a view captura e devolve como 400 (ver `apps.catalog.views`)."""


def baixar_imagem_de_url(url: str) -> ContentFile:
    partes = urlparse(url)
    if partes.scheme not in ("http", "https"):
        raise ImagemUrlInvalida("URL precisa começar com http:// ou https://.")

    try:
        resposta = requests.get(url, timeout=TIMEOUT_SEGUNDOS, stream=True, headers={"User-Agent": "EntreOdds/1.0"})
    except requests.RequestException as exc:
        raise ImagemUrlInvalida(f"Não foi possível baixar a imagem: {exc}") from exc

    if resposta.status_code != 200:
        raise ImagemUrlInvalida(f"A URL respondeu com status {resposta.status_code}.")

    content_type = (resposta.headers.get("Content-Type") or "").split(";")[0].strip().lower()
    if not content_type.startswith("image/"):
        raise ImagemUrlInvalida(f"A URL não aponta para uma imagem (Content-Type: {content_type or 'desconhecido'}).")

    conteudo = bytearray()
    for pedaco in resposta.iter_content(chunk_size=65536):
        conteudo.extend(pedaco)
        if len(conteudo) > TAMANHO_MAXIMO_BYTES:
            raise ImagemUrlInvalida("Imagem maior que 8MB — muito grande.")

    extensao = mimetypes.guess_extension(content_type) or ".jpg"
    nome_arquivo = (partes.path.rsplit("/", 1)[-1] or "imagem").split("?")[0]
    if "." not in nome_arquivo:
        nome_arquivo += extensao

    return ContentFile(bytes(conteudo), name=nome_arquivo)
