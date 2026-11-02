"""Serve catalog images on deployments without a separate media web server."""
import mimetypes
from pathlib import PurePosixPath
from django.core.files.storage import default_storage
from django.http import FileResponse, Http404
from django.views.decorators.http import require_safe
from .models import Competition, Team, Player


@require_safe
def catalog_image(request, path):
    name = PurePosixPath(path)
    if name.is_absolute() or ".." in name.parts or "\\" in path:
        raise Http404
    prefix = name.parts[0] if name.parts else ""
    model, field = {"teams": (Team, "logo"), "competitions": (Competition, "logo"), "players": (Player, "photo")}.get(prefix, (None, None))
    if model is None or not model.objects.filter(**{field: path}).exists() or not default_storage.exists(path):
        raise Http404
    response = FileResponse(default_storage.open(path, "rb"), content_type=mimetypes.guess_type(path)[0] or "application/octet-stream")
    response["Cache-Control"] = "public, max-age=3600"
    response["X-Content-Type-Options"] = "nosniff"
    return response
