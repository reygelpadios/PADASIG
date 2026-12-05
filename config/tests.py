from django.test import SimpleTestCase, override_settings


class HealthCheckTests(SimpleTestCase):
    def test_health_endpoint_is_get_only_and_not_cached(self):
        response = self.client.get("/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertIn("no-cache", response.headers["Cache-Control"])
        self.assertEqual(self.client.post("/health/").status_code, 405)

    @override_settings(
        SECURE_SSL_REDIRECT=True,
        SECURE_REDIRECT_EXEMPT=[r"^health/$"],
    )
    def test_health_endpoint_bypasses_https_redirect_for_platform_probe(self):
        response = self.client.get("/health/", secure=False)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
