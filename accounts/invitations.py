"""Persistent invitation delivery that can later be wrapped by another worker."""

from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.db.models import F
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .email_delivery import EmailDeliveryError, retry_delay, send_invitation_email
from .models import SeniorInvitation


def activation_url(invitation):
    user = invitation.senior.user
    path = reverse(
        "accounts:activate",
        args=[urlsafe_base64_encode(force_bytes(user.pk)), default_token_generator.make_token(user)],
    )
    return f"{settings.PADASIG_PUBLIC_BASE_URL.rstrip('/')}{path}"


def claim_next_invitation():
    now = timezone.now()
    stale_before = now - timedelta(seconds=settings.INVITATION_LOCK_TIMEOUT_SECONDS)
    with transaction.atomic():
        SeniorInvitation.objects.filter(
            status=SeniorInvitation.Status.PROCESSING,
            locked_at__lt=stale_before,
        ).update(
            status=SeniorInvitation.Status.FAILED,
            locked_at=None,
            lock_token=None,
            next_attempt_at=now,
            last_error="Previous delivery worker stopped before completion.",
        )
        invitation = (
            SeniorInvitation.objects.select_for_update(skip_locked=True)
            .select_related("senior__user")
            .filter(
                status__in=[SeniorInvitation.Status.PENDING, SeniorInvitation.Status.FAILED],
                next_attempt_at__lte=now,
                attempts__lt=F("max_attempts"),
            )
            .order_by("next_attempt_at", "created_at")
            .first()
        )
        if not invitation:
            return None
        invitation.status = SeniorInvitation.Status.PROCESSING
        invitation.attempts += 1
        invitation.locked_at = now
        invitation.lock_token = uuid4()
        invitation.save(update_fields=["status", "attempts", "locked_at", "lock_token", "updated_at"])
        return invitation


def deliver_invitation(invitation):
    lock_token = invitation.lock_token
    try:
        context = {
            "senior": invitation.senior,
            "activation_url": activation_url(invitation),
            "expiry_hours": settings.PASSWORD_RESET_TIMEOUT // 3600,
        }
        body = render_to_string("accounts/email/senior_invitation.txt", context)
        if settings.EMAIL_PROVIDER == "brevo":
            sent_today = SeniorInvitation.objects.filter(
                delivery_provider="brevo",
                status=SeniorInvitation.Status.SENT,
                sent_at__date=timezone.localdate(),
            ).count()
            if sent_today >= settings.BREVO_DAILY_SEND_LIMIT:
                raise EmailDeliveryError(
                    "The configured Brevo daily safety limit has been reached.",
                    retryable=True,
                    retry_after_seconds=24 * 60 * 60,
                )
        receipt = send_invitation_email(
            recipient_email=invitation.email,
            recipient_name=invitation.senior.full_name,
            subject="Activate your PADASIG senior account",
            text_body=body,
        )
    except EmailDeliveryError as error:
        with transaction.atomic():
            current = SeniorInvitation.objects.select_for_update().get(pk=invitation.pk)
            if current.lock_token != lock_token or current.status != SeniorInvitation.Status.PROCESSING:
                return False
            current.status = SeniorInvitation.Status.FAILED
            current.next_attempt_at = timezone.now() + retry_delay(error, attempts=current.attempts)
            current.locked_at = None
            current.lock_token = None
            current.last_error = str(error)[:500]
            current.delivery_uncertain = error.uncertain
            if not error.retryable or error.uncertain:
                current.attempts = current.max_attempts
            current.save(update_fields=[
                "status", "attempts", "next_attempt_at", "locked_at", "lock_token",
                "last_error", "delivery_uncertain", "updated_at",
            ])
        return False
    except Exception as error:
        with transaction.atomic():
            current = SeniorInvitation.objects.select_for_update().get(pk=invitation.pk)
            if current.lock_token != lock_token or current.status != SeniorInvitation.Status.PROCESSING:
                return False
            delay = min(
                settings.INVITATION_RETRY_BASE_SECONDS * (2 ** max(current.attempts - 1, 0)),
                settings.INVITATION_RETRY_MAX_SECONDS,
            )
            current.status = SeniorInvitation.Status.FAILED
            current.next_attempt_at = timezone.now() + timedelta(seconds=delay)
            current.locked_at = None
            current.lock_token = None
            current.last_error = str(error)[:500]
            current.delivery_uncertain = False
            current.save(update_fields=[
                "status", "next_attempt_at", "locked_at", "lock_token", "last_error",
                "delivery_uncertain", "updated_at",
            ])
        return False

    with transaction.atomic():
        current = SeniorInvitation.objects.select_for_update().get(pk=invitation.pk)
        if current.lock_token != lock_token or current.status != SeniorInvitation.Status.PROCESSING:
            return False
        current.status = SeniorInvitation.Status.SENT
        current.sent_at = timezone.now()
        current.delivery_provider = receipt.provider
        current.provider_message_id = receipt.message_id
        current.delivery_uncertain = False
        current.locked_at = None
        current.lock_token = None
        current.last_error = ""
        current.save(update_fields=[
            "status", "sent_at", "delivery_provider", "provider_message_id",
            "delivery_uncertain", "locked_at", "lock_token", "last_error", "updated_at",
        ])
    return True


def requeue_invitation_with_new_token(invitation_id, *, allow_uncertain=False):
    """Invalidate the old activation token and queue an unactivated invitation.

    Delivery remains the responsibility of the invitation worker. This function
    never sends email itself.
    """
    with transaction.atomic():
        invitation = (
            SeniorInvitation.objects.select_for_update()
            .select_related("senior__user")
            .get(pk=invitation_id)
        )
        if invitation.activated_at is not None:
            raise ValueError("An activated invitation cannot be resent.")
        if invitation.delivery_uncertain and not allow_uncertain:
            raise ValueError(
                "The previous delivery outcome is uncertain. Check the provider's "
                "transactional logs, then use the explicit confirmation option "
                "only if the provider did not accept it."
            )

        user = invitation.senior.user
        if user.has_usable_password():
            raise ValueError(
                "The account already has a usable password; refusing to rotate it automatically."
            )

        # Django activation tokens include the password hash. Generating a new
        # unusable-password hash invalidates every previously exposed token.
        user.set_unusable_password()
        user.save(update_fields=["password"])

        invitation.status = SeniorInvitation.Status.PENDING
        invitation.attempts = 0
        invitation.next_attempt_at = timezone.now()
        invitation.locked_at = None
        invitation.lock_token = None
        invitation.sent_at = None
        invitation.last_error = ""
        invitation.delivery_provider = ""
        invitation.provider_message_id = ""
        invitation.delivery_uncertain = False
        invitation.save(update_fields=[
            "status", "attempts", "next_attempt_at", "locked_at", "lock_token",
            "sent_at", "last_error", "delivery_provider", "provider_message_id",
            "delivery_uncertain", "updated_at",
        ])
        return invitation
