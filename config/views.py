from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@never_cache
@require_GET
def health(request):
    """Minimal liveness endpoint with no database or secret disclosure."""
    return JsonResponse({"status": "ok"})
