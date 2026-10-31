import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from .settings import load_local_environment


class HealthTest(SimpleTestCase):
    def test_health(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_local_environment_does_not_override_process_environment(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {"DJANGO_SECRET_KEY": "override"}, clear=True):
            path = Path(directory) / ".env"
            path.write_text("DJANGO_SECRET_KEY=local\nDJANGO_DEBUG=1\nOTHER=value\n")
            load_local_environment(path)
            self.assertEqual(os.environ["DJANGO_SECRET_KEY"], "override")
            self.assertEqual(os.environ["DJANGO_DEBUG"], "1")
            self.assertNotIn("OTHER", os.environ)


class UserSmokeTest(TestCase):
    def test_custom_user_is_stored_with_a_hashed_password(self):
        user = get_user_model().objects.create_user(username="smoke", password="test-password")
        self.assertNotEqual(user.password, "test-password")
        self.assertTrue(get_user_model().objects.get(pk=user.pk).check_password("test-password"))
