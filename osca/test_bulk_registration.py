from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from accounts.administration import ensure_administrator
from accounts.invitations import claim_next_invitation, deliver_invitation
from accounts.models import BulkSeniorImport, Senior, SeniorInvitation
from osca.bulk_registration import create_accounts_from_batch, retry_failed_invitations


class FakeBrevoResponse:
    def __init__(self, body=b'{"messageId":"fictional-brevo-message"}'):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def getcode(self):
        return 201

    def read(self, _limit=-1):
        return self.body


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    EMAIL_PROVIDER="smtp",
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PADASIG_PUBLIC_BASE_URL="https://padasig.example.test",
)
class BulkSeniorRegistrationTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_user(
            "bulk_admin", password="AdminPass123!", is_staff=True
        )
        self.admin.groups.add(ensure_administrator())
        self.client.force_login(self.admin)

    def csv_upload(self, rows, name="seniors.csv"):
        header = "senior_id,full_name,date_of_birth,barangay,address,email,mobile_number\n"
        body = "\n".join(",".join(row) for row in rows)
        return SimpleUploadedFile(name, (header + body + "\n").encode("utf-8"), content_type="text/csv")

    def valid_rows(self):
        return [
            ("01001", "Maria Santos", "1950-01-02", "San Antonio", "One Main Street", "maria@example.test", "09171234567"),
            ("01002", "Jose Reyes", "1948-03-04", "Kapitolyo", "Two Main Street", "jose@example.test", "+639181234567"),
        ]

    def upload_valid_batch(self):
        response = self.client.post(reverse("osca:senior_bulk"), {"csv_file": self.csv_upload(self.valid_rows())})
        batch = BulkSeniorImport.objects.get()
        self.assertRedirects(response, reverse("osca:senior_bulk_review", args=[batch.pk]))
        return batch

    def test_registration_choice_and_template(self):
        page = self.client.get(reverse("osca:seniors"))
        self.assertContains(page, "Manual registration")
        self.assertContains(page, "Bulk registration")
        self.assertContains(page, 'name="registration_method"', count=2)
        self.assertContains(page, 'data-registration-choice-continue')
        self.assertContains(page, 'type="submit" disabled')
        self.assertContains(page, f'data-registration-url="{reverse("osca:senior_create")}"')
        self.assertContains(page, f'data-registration-url="{reverse("osca:senior_bulk")}"')
        template = self.client.get(reverse("osca:senior_bulk_template"))
        self.assertTrue(template.content.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"senior_id,full_name,date_of_birth,barangay,address,email,mobile_number", template.content)

    def test_valid_import_creates_accounts_and_queues_invitations(self):
        batch = self.upload_valid_batch()
        self.assertEqual(batch.status, BulkSeniorImport.Status.VALIDATED)
        response = self.client.post(reverse("osca:senior_bulk_create", args=[batch.pk]), {"confirm": "yes"})
        self.assertRedirects(response, reverse("osca:senior_bulk_result", args=[batch.pk]))
        self.assertEqual(Senior.objects.filter(senior_id__in=["01001", "01002"]).count(), 2)
        self.assertEqual(SeniorInvitation.objects.count(), 2)
        self.assertFalse(get_user_model().objects.get(username="senior_01001").has_usable_password())
        batch.refresh_from_db()
        self.assertEqual(batch.status, BulkSeniorImport.Status.CREATED)
        self.assertEqual(batch.validated_payload, [])

    def test_any_invalid_or_duplicate_row_rejects_entire_import(self):
        rows = self.valid_rows()
        rows[1] = ("01001", rows[1][1], rows[1][2], rows[1][3], rows[1][4], "bad-email", "123")
        response = self.client.post(reverse("osca:senior_bulk"), {"csv_file": self.csv_upload(rows)})
        self.assertEqual(response.status_code, 422)
        batch = BulkSeniorImport.objects.get()
        self.assertEqual(batch.status, BulkSeniorImport.Status.INVALID)
        self.assertGreater(batch.invalid_records, 0)
        self.assertGreater(batch.duplicate_records, 0)
        self.assertEqual(Senior.objects.count(), 0)
        report = self.client.get(reverse("osca:senior_bulk_errors", args=[batch.pk]))
        self.assertContains(report, "row_number,affected_field,validation_message")

    def test_creation_rolls_back_if_one_account_fails(self):
        batch = self.upload_valid_batch()
        from accounts.registration import create_senior_account as real_create
        calls = 0

        def fail_second(**kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("simulated failure")
            return real_create(**kwargs)

        with patch("osca.bulk_registration.create_senior_account", side_effect=fail_second):
            with self.assertRaises(RuntimeError):
                create_accounts_from_batch(actor=self.admin, batch_id=batch.pk)
        self.assertFalse(Senior.objects.filter(senior_id__in=["01001", "01002"]).exists())
        self.assertFalse(SeniorInvitation.objects.exists())

    def create_batch_accounts(self):
        batch = self.upload_valid_batch()
        self.client.post(reverse("osca:senior_bulk_create", args=[batch.pk]), {"confirm": "yes"})
        return batch

    def test_queue_delivery_and_worker_locking(self):
        self.create_batch_accounts()
        claimed = claim_next_invitation()
        self.assertIsNotNone(claimed)
        second = claim_next_invitation()
        self.assertIsNotNone(second)
        self.assertNotEqual(second.pk, claimed.pk)
        self.assertIsNone(claim_next_invitation())
        SeniorInvitation.objects.update(
            status=SeniorInvitation.Status.PENDING,
            lock_token=None,
            locked_at=None,
            attempts=0,
        )
        call_command("process_invitation_queue", limit=10)
        self.assertEqual(SeniorInvitation.objects.filter(status=SeniorInvitation.Status.SENT).count(), 2)
        self.assertEqual(len(mail.outbox), 2)
        self.assertIn("https://padasig.example.test/activate/", mail.outbox[0].body)

    def test_failed_email_can_be_manually_retried_without_new_accounts(self):
        batch = self.create_batch_accounts()
        with patch("accounts.email_delivery.send_mail", side_effect=OSError("mail server unavailable")):
            call_command("process_invitation_queue", limit=2)
        self.assertEqual(batch.invitations.filter(status=SeniorInvitation.Status.FAILED).count(), 2)
        senior_count = Senior.objects.count()
        response = self.client.post(reverse("osca:senior_bulk_retry", args=[batch.pk]))
        self.assertRedirects(response, reverse("osca:senior_bulk_result", args=[batch.pk]))
        self.assertEqual(Senior.objects.count(), senior_count)
        self.assertEqual(batch.invitations.filter(status=SeniorInvitation.Status.PENDING).count(), 2)

    @override_settings(
        EMAIL_PROVIDER="disabled",
        EMAIL_BACKEND="django.core.mail.backends.dummy.EmailBackend",
    )
    def test_disabled_provider_is_not_recorded_as_delivery(self):
        self.create_batch_accounts()
        claimed = claim_next_invitation()
        self.assertFalse(deliver_invitation(claimed))
        claimed.refresh_from_db()
        self.assertEqual(claimed.status, SeniorInvitation.Status.FAILED)
        self.assertEqual(claimed.attempts, claimed.max_attempts)
        self.assertIsNone(claimed.sent_at)
        self.assertIn("disabled", claimed.last_error)

    def test_zero_delivery_count_is_recorded_as_failure(self):
        self.create_batch_accounts()
        claimed = claim_next_invitation()
        with patch("accounts.email_delivery.send_mail", return_value=0):
            self.assertFalse(deliver_invitation(claimed))
        claimed.refresh_from_db()
        self.assertEqual(claimed.status, SeniorInvitation.Status.FAILED)
        self.assertIsNone(claimed.sent_at)
        self.assertIn("accepted no recipients", claimed.last_error)

    @override_settings(
        EMAIL_PROVIDER="brevo",
        BREVO_API_KEY="test-key",
        BREVO_API_URL="https://api.brevo.test/v3/smtp/email",
        BREVO_SENDER_EMAIL="verified@example.test",
        BREVO_SENDER_NAME="PADASIG",
        BREVO_TIMEOUT_SECONDS=10,
        BREVO_DAILY_SEND_LIMIT=300,
    )
    @patch("accounts.email_delivery.urlopen", return_value=FakeBrevoResponse())
    def test_brevo_acceptance_preserves_queue_and_activation_link(self, mocked_open):
        self.create_batch_accounts()
        claimed = claim_next_invitation()

        self.assertTrue(deliver_invitation(claimed))

        claimed.refresh_from_db()
        self.assertEqual(claimed.status, SeniorInvitation.Status.SENT)
        self.assertEqual(claimed.delivery_provider, "brevo")
        self.assertEqual(claimed.provider_message_id, "fictional-brevo-message")
        self.assertFalse(claimed.delivery_uncertain)
        request = mocked_open.call_args.args[0]
        self.assertIn(b"https://padasig.example.test/activate/", request.data)

    @override_settings(
        EMAIL_PROVIDER="brevo",
        BREVO_API_KEY="test-key",
        BREVO_API_URL="https://api.brevo.test/v3/smtp/email",
        BREVO_SENDER_EMAIL="verified@example.test",
        BREVO_SENDER_NAME="PADASIG",
        BREVO_TIMEOUT_SECONDS=10,
        BREVO_DAILY_SEND_LIMIT=300,
    )
    @patch("accounts.email_delivery.urlopen", side_effect=TimeoutError("timed out"))
    def test_uncertain_brevo_outcome_is_not_retried_or_duplicated(self, _mocked_open):
        batch = self.create_batch_accounts()
        claimed = claim_next_invitation()

        self.assertFalse(deliver_invitation(claimed))

        claimed.refresh_from_db()
        self.assertEqual(claimed.status, SeniorInvitation.Status.FAILED)
        self.assertTrue(claimed.delivery_uncertain)
        self.assertEqual(claimed.attempts, claimed.max_attempts)
        self.assertEqual(retry_failed_invitations(batch), 0)
        next_invitation = claim_next_invitation()
        self.assertIsNotNone(next_invitation)
        self.assertNotEqual(next_invitation.pk, claimed.pk)

    @override_settings(
        EMAIL_PROVIDER="brevo",
        BREVO_API_KEY="test-key",
        BREVO_API_URL="https://api.brevo.test/v3/smtp/email",
        BREVO_SENDER_EMAIL="verified@example.test",
        BREVO_SENDER_NAME="PADASIG",
        BREVO_TIMEOUT_SECONDS=10,
        BREVO_DAILY_SEND_LIMIT=1,
    )
    @patch("accounts.email_delivery.urlopen")
    def test_brevo_daily_safety_limit_defers_without_api_request(self, mocked_open):
        batch = self.create_batch_accounts()
        first, second = list(batch.invitations.order_by("created_at"))
        first.status = SeniorInvitation.Status.SENT
        first.sent_at = timezone.now()
        first.delivery_provider = "brevo"
        first.save(update_fields=[
            "status", "sent_at", "delivery_provider", "updated_at",
        ])

        claimed = claim_next_invitation()
        self.assertEqual(claimed.pk, second.pk)
        self.assertFalse(deliver_invitation(claimed))

        claimed.refresh_from_db()
        self.assertEqual(claimed.status, SeniorInvitation.Status.FAILED)
        self.assertFalse(claimed.delivery_uncertain)
        self.assertLess(claimed.attempts, claimed.max_attempts)
        self.assertGreater(claimed.next_attempt_at, timezone.now() + timedelta(hours=23))
        mocked_open.assert_not_called()

    def test_requeue_command_invalidates_old_token_without_sending(self):
        self.create_batch_accounts()
        invitation = SeniorInvitation.objects.select_related("senior__user").first()
        user = invitation.senior.user
        old_token = default_token_generator.make_token(user)
        invitation.status = SeniorInvitation.Status.SENT
        invitation.sent_at = timezone.now()
        invitation.attempts = 1
        invitation.save(update_fields=["status", "sent_at", "attempts", "updated_at"])

        call_command("requeue_senior_invitation", str(invitation.pk))

        invitation.refresh_from_db()
        user.refresh_from_db()
        self.assertFalse(default_token_generator.check_token(user, old_token))
        self.assertEqual(invitation.status, SeniorInvitation.Status.PENDING)
        self.assertEqual(invitation.attempts, 0)
        self.assertIsNone(invitation.sent_at)
        self.assertEqual(len(mail.outbox), 0)

    def test_uncertain_invitation_requires_provider_log_confirmation_to_requeue(self):
        self.create_batch_accounts()
        invitation = SeniorInvitation.objects.select_related("senior__user").first()
        invitation.status = SeniorInvitation.Status.FAILED
        invitation.delivery_uncertain = True
        invitation.attempts = invitation.max_attempts
        invitation.last_error = "Uncertain test outcome"
        invitation.save(update_fields=[
            "status", "delivery_uncertain", "attempts", "last_error", "updated_at",
        ])

        with self.assertRaises(CommandError):
            call_command("requeue_senior_invitation", str(invitation.pk))

        call_command(
            "requeue_senior_invitation",
            str(invitation.pk),
            confirm_not_accepted=True,
        )
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, SeniorInvitation.Status.PENDING)
        self.assertFalse(invitation.delivery_uncertain)
        self.assertEqual(invitation.attempts, 0)

    def test_activation_is_single_use_and_expired_tokens_are_rejected(self):
        self.create_batch_accounts()
        invitation = SeniorInvitation.objects.select_related("senior__user").first()
        user = invitation.senior.user
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        url = reverse("accounts:activate", args=[uid, token])
        response = self.client.post(url, {"new_password1": "FreshSecurePass123!", "new_password2": "FreshSecurePass123!"})
        self.assertRedirects(response, reverse("accounts:onboarding"))
        self.assertEqual(self.client.get(url).status_code, 400)

        other = batch_invitation = SeniorInvitation.objects.select_related("senior__user").last()
        other_user = batch_invitation.senior.user
        timestamp = default_token_generator._num_seconds(default_token_generator._now()) - 172801
        expired = default_token_generator._make_token_with_timestamp(other_user, timestamp, default_token_generator.secret)
        expired_url = reverse("accounts:activate", args=[urlsafe_base64_encode(force_bytes(other_user.pk)), expired])
        self.assertEqual(self.client.get(expired_url).status_code, 400)
