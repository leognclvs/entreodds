"""Cache curto para leituras públicas (anônimas) da API.

Cada consulta ao banco remoto (Neon) custa dezenas/centenas de ms; as telas
públicas (classificação, jogos, artilharia...) são idênticas para todos os
visitantes. Guardamos a resposta por alguns segundos no processo e avisamos o
navegador (Cache-Control) — sem tocar em nada que dependa de usuário logado.
"""
from django.conf import settings
from django.core.cache import cache

PUBLIC_PREFIXES = ("/api/catalog/", "/api/sofascore/", "/api/content/articles", "/api/content/authors")
NEVER = ("/leagues/status", "/probe", "/image/")


class PublicReadCacheMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ttl = getattr(settings, "PUBLIC_CACHE_SECONDS", 0)
        cacheable = (
            ttl > 0 and request.method == "GET"
            and request.path.startswith(PUBLIC_PREFIXES) and not any(n in request.path for n in NEVER)
            and "HTTP_AUTHORIZATION" not in request.META and "sessionid" not in request.COOKIES
        )
        if not cacheable:
            return self.get_response(request)
        key = "pub:" + request.get_full_path()
        hit = cache.get(key)
        if hit is not None:
            from django.http import HttpResponse
            response = HttpResponse(hit[0], content_type=hit[1], status=200)
            response["X-Cache"] = "HIT"
        else:
            response = self.get_response(request)
            if response.status_code != 200 or getattr(response, "streaming", False):
                return response
            response.render() if hasattr(response, "render") else None
            cache.set(key, (response.content, response["Content-Type"]), ttl)
            response["X-Cache"] = "MISS"
        response["Cache-Control"] = f"public, max-age={ttl}"
        return response
