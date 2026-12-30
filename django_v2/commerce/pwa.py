"""Public installation assets for Sacolícia Client, never customer data."""
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.templatetags.static import static
from django.urls import reverse
from django.views.decorators.http import require_safe


@require_safe
def manifest(request):
    return JsonResponse({
        "id": "/cliente/entrar/",
        "name": "Sacolícia Client",
        "short_name": "Sacolícia Client",
        "description": "Vitrine, carrinho e pedidos da Sacolícia Carioca.",
        "lang": "pt-BR",
        "start_url": reverse("customer_login"),
        "scope": "/",
        "display": "standalone",
        "background_color": "#fff3dc",
        "theme_color": "#b90920",
        "icons": [
            {"src": static("commerce/pwa/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("commerce/pwa/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": static("commerce/pwa/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }, content_type="application/manifest+json", headers={"Cache-Control": "no-cache"})


@require_safe
def service_worker(request):
    source = Path(__file__).parent / "static" / "commerce" / "pwa" / "worker.js"
    return HttpResponse(source.read_text(encoding="utf-8"), content_type="application/javascript; charset=utf-8", headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})
