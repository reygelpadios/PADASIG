"""Explicit invitation email providers with conservative retry semantics."""

from dataclasses import dataclass
from datetime import timedelta
import json
from socket import timeout as SocketTimeout
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail import send_mail


@dataclass(frozen=True)
class EmailDeliveryReceipt:
    provider: str
    message_id: str = ""


class EmailDeliveryError(RuntimeError):
    """A provider failure with enough information for safe queue handling."""

    def __init__(
        self,
        message,
        *,
        retryable=True,
        uncertain=False,
        retry_after_seconds=None,
    ):
        super().__init__(message)
        self.retryable = retryable
        self.uncertain = uncertain
        self.retry_after_seconds = retry_after_seconds


def _retry_after_seconds(headers):
    value = headers.get("Retry-After", "") if headers else ""
    try:
        return max(int(value), 1)
    except (TypeError, ValueError):
        return None


def _brevo_error_code(payload):
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, TypeError):
        return ""
    code = data.get("code", "") if isinstance(data, dict) else ""
    return str(code)[:80]


def send_brevo_email(*, recipient_email, recipient_name, subject, text_body):
    payload = json.dumps(
        {
            "sender": {
                "email": settings.BREVO_SENDER_EMAIL,
                "name": settings.BREVO_SENDER_NAME,
            },
            "to": [{"email": recipient_email, "name": recipient_name}],
            "subject": subject,
            "textContent": text_body,
            "tags": ["padasig-invitation"],
        }
    ).encode("utf-8")
    request = Request(
        settings.BREVO_API_URL,
        data=payload,
        method="POST",
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "api-key": settings.BREVO_API_KEY,
            "User-Agent": "PADASIG/1.0",
        },
    )

    try:
        with urlopen(request, timeout=settings.BREVO_TIMEOUT_SECONDS) as response:
            status = response.getcode()
            response_body = response.read(16_384)
    except HTTPError as error:
        error_body = error.read(4_096)
        code = _brevo_error_code(error_body)
        suffix = f" ({code})" if code else ""
        if error.code == 429:
            raise EmailDeliveryError(
                f"Brevo rate limit rejected the request{suffix}.",
                retryable=True,
                retry_after_seconds=_retry_after_seconds(error.headers),
            ) from error
        if error.code == 408 or 500 <= error.code <= 599:
            raise EmailDeliveryError(
                f"Brevo temporarily rejected the request with HTTP {error.code}{suffix}.",
                retryable=True,
            ) from error
        raise EmailDeliveryError(
            f"Brevo rejected the request with HTTP {error.code}{suffix}.",
            retryable=False,
        ) from error
    except (URLError, SocketTimeout, TimeoutError, ConnectionError, OSError) as error:
        # A disconnected client cannot prove whether Brevo accepted the request.
        # Automatic retry could therefore send a duplicate activation email.
        raise EmailDeliveryError(
            "Brevo delivery outcome is uncertain after a transport failure; "
            "check Brevo transactional logs before any manual retry.",
            retryable=False,
            uncertain=True,
        ) from error

    if status != 201:
        raise EmailDeliveryError(
            f"Brevo returned unexpected HTTP {status}; delivery outcome is uncertain.",
            retryable=False,
            uncertain=True,
        )
    try:
        result = json.loads(response_body.decode("utf-8"))
        message_id = str(result.get("messageId", "")).strip()
    except (UnicodeDecodeError, ValueError, AttributeError):
        message_id = ""
    if not message_id:
        raise EmailDeliveryError(
            "Brevo accepted the request without a message ID; delivery outcome is uncertain.",
            retryable=False,
            uncertain=True,
        )
    return EmailDeliveryReceipt(provider="brevo", message_id=message_id[:255])


def send_invitation_email(*, recipient_email, recipient_name, subject, text_body):
    provider = settings.EMAIL_PROVIDER
    if provider == "disabled":
        raise EmailDeliveryError(
            "Email delivery is disabled; no provider request was made.",
            retryable=False,
        )
    if provider == "smtp":
        delivered_count = send_mail(
            subject=subject,
            message=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient_email],
            fail_silently=False,
        )
        if delivered_count < 1:
            raise EmailDeliveryError(
                "The configured SMTP backend accepted no recipients.",
                retryable=True,
            )
        return EmailDeliveryReceipt(provider="smtp")
    if provider == "brevo":
        return send_brevo_email(
            recipient_email=recipient_email,
            recipient_name=recipient_name,
            subject=subject,
            text_body=text_body,
        )
    # Settings validates this at startup; retain a defensive runtime guard.
    raise EmailDeliveryError("Unsupported email provider.", retryable=False)


def retry_delay(error, *, attempts):
    if error.retry_after_seconds:
        return timedelta(seconds=error.retry_after_seconds)
    seconds = min(
        settings.INVITATION_RETRY_BASE_SECONDS * (2 ** max(attempts - 1, 0)),
        settings.INVITATION_RETRY_MAX_SECONDS,
    )
    return timedelta(seconds=seconds)
