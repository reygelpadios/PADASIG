from datetime import timedelta
from ipaddress import ip_address

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from .models import LoginThrottle
from .validators import normalize_senior_id


def throttle_key(kind, value):
    return salted_hmac("padasig-login", f"{kind}:{value}", algorithm="sha256").hexdigest()


def client_ip(request):
    """Return a normalized client IP without trusting arbitrary proxy headers."""
    candidate = request.META.get("REMOTE_ADDR", "").strip()
    if settings.TRUST_RAILWAY_PROXY_HEADERS:
        # Railway documents X-Real-IP as the original client address. Do not
        # accept X-Forwarded-For: it is a chain and can contain client input.
        railway_ip = request.META.get("HTTP_X_REAL_IP", "").strip()
        if railway_ip and "," not in railway_ip:
            candidate = railway_ip
    try:
        return ip_address(candidate).compressed
    except ValueError:
        # Missing or malformed trusted metadata must not collapse into an
        # attacker-selected forwarded value.
        remote_addr = request.META.get("REMOTE_ADDR", "").strip()
        try:
            return ip_address(remote_addr).compressed
        except ValueError:
            return "unknown"


def authenticate_senior(request, senior_id, password):
    return authenticate_with_throttle(
        request, "id", normalize_senior_id(senior_id),
        senior_id=senior_id, password=password,
    )


def authenticate_with_throttle(request, kind, identifier, **credentials):
    """Reuse locked database counters for senior and staff authentication."""
    now = timezone.now()
    window = timedelta(seconds=settings.LOGIN_LOCK_SECONDS)
    id_key = throttle_key(kind, identifier)
    keys = sorted([id_key, throttle_key("ip", client_ip(request))])
    with transaction.atomic():
        for key in keys:
            LoginThrottle.objects.get_or_create(key=key, defaults={"window_started_at": now})
        counters = list(LoginThrottle.objects.select_for_update().filter(key__in=keys).order_by("key"))
        if any(row.locked_until and row.locked_until > now for row in counters):
            return None
        for row in counters:
            if now - row.window_started_at >= window:
                row.failures, row.locked_until, row.window_started_at = 0, None, now
        user = authenticate(request, **credentials)
        for row in counters:
            if user is None:
                row.failures += 1
                if row.failures >= settings.LOGIN_FAILURE_LIMIT:
                    row.locked_until = now + window
            elif row.key == id_key:
                row.failures, row.locked_until = 0, None
            row.save()
        return user
