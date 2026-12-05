from io import BytesIO
import json
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from django.test import SimpleTestCase, override_settings

from .email_delivery import EmailDeliveryError, send_brevo_email


class FakeResponse:
    def __init__(self, body, status=201):
        self.body = body
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def getcode(self):
        return self.status

    def read(self, _limit=-1):
        return self.body


@override_settings(
    BREVO_API_KEY="test-secret-key",
    BREVO_API_URL="https://api.brevo.test/v3/smtp/email",
    BREVO_SENDER_EMAIL="verified@example.test",
    BREVO_SENDER_NAME="PADASIG",
    BREVO_TIMEOUT_SECONDS=7,
)
class BrevoEmailDeliveryTests(SimpleTestCase):
    def send(self):
        return send_brevo_email(
            recipient_email="senior@example.test",
            recipient_name="Fictional Senior",
            subject="Activate your PADASIG senior account",
            text_body="Fictional activation message",
        )

    @patch("accounts.email_delivery.urlopen")
    def test_posts_expected_transactional_payload_and_returns_message_id(self, mocked_open):
        mocked_open.return_value = FakeResponse(b'{"messageId":"brevo-message-123"}')

        receipt = self.send()

        self.assertEqual(receipt.provider, "brevo")
        self.assertEqual(receipt.message_id, "brevo-message-123")
        request = mocked_open.call_args.args[0]
        payload = json.loads(request.data)
        self.assertEqual(request.full_url, "https://api.brevo.test/v3/smtp/email")
        self.assertEqual(payload["sender"]["email"], "verified@example.test")
        self.assertEqual(payload["to"][0]["email"], "senior@example.test")
        self.assertEqual(payload["textContent"], "Fictional activation message")
        self.assertEqual(mocked_open.call_args.kwargs["timeout"], 7)
        self.assertEqual(request.headers["Api-key"], "test-secret-key")

    @patch("accounts.email_delivery.urlopen")
    def test_rate_limit_is_retryable_and_honors_retry_after(self, mocked_open):
        mocked_open.side_effect = HTTPError(
            "https://api.brevo.test/v3/smtp/email",
            429,
            "Too Many Requests",
            {"Retry-After": "120"},
            BytesIO(b'{"code":"too_many_requests"}'),
        )

        with self.assertRaises(EmailDeliveryError) as raised:
            self.send()

        self.assertTrue(raised.exception.retryable)
        self.assertFalse(raised.exception.uncertain)
        self.assertEqual(raised.exception.retry_after_seconds, 120)

    @patch("accounts.email_delivery.urlopen")
    def test_bad_request_is_permanent_without_leaking_response_body(self, mocked_open):
        mocked_open.side_effect = HTTPError(
            "https://api.brevo.test/v3/smtp/email",
            400,
            "Bad Request",
            {},
            BytesIO(b'{"code":"invalid_parameter","message":"recipient-secret"}'),
        )

        with self.assertRaises(EmailDeliveryError) as raised:
            self.send()

        self.assertFalse(raised.exception.retryable)
        self.assertFalse(raised.exception.uncertain)
        self.assertNotIn("recipient-secret", str(raised.exception))

    @patch("accounts.email_delivery.urlopen", side_effect=URLError("connection reset"))
    def test_transport_failure_is_uncertain_and_not_auto_retryable(self, _mocked_open):
        with self.assertRaises(EmailDeliveryError) as raised:
            self.send()

        self.assertFalse(raised.exception.retryable)
        self.assertTrue(raised.exception.uncertain)
        self.assertIn("transactional logs", str(raised.exception))

    @patch("accounts.email_delivery.urlopen")
    def test_success_without_message_id_is_uncertain(self, mocked_open):
        mocked_open.return_value = FakeResponse(b"{}")

        with self.assertRaises(EmailDeliveryError) as raised:
            self.send()

        self.assertFalse(raised.exception.retryable)
        self.assertTrue(raised.exception.uncertain)
