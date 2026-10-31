from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase


class LocalTrustedOriginTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.admin = users.create_superuser('csrf_admin', password='test-password')
        cls.customer = users.create_user('csrf_customer', password='test-password')

    def client_with_token(self):
        client = Client(enforce_csrf_checks=True, HTTP_HOST='127.0.0.1:8000')
        client.force_login(self.admin)
        client.get('/api/auth/session/')
        return client, client.cookies['csrftoken'].value

    def test_only_the_two_local_development_origins_are_trusted(self):
        self.assertEqual(set(settings.CSRF_TRUSTED_ORIGINS), {'http://127.0.0.1:5173', 'http://localhost:5173'})
        self.assertIn('django.middleware.csrf.CsrfViewMiddleware', settings.MIDDLEWARE)

    def test_trusted_origins_with_token_can_mutate_authenticated_api(self):
        for origin in ('http://127.0.0.1:5173', 'http://localhost:5173'):
            with self.subTest(origin=origin):
                client, token = self.client_with_token()
                response = client.patch(f'/api/administration/users/{self.customer.id}/', data='{"role":"hotel_owner"}', content_type='application/json', HTTP_ORIGIN=origin, HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 200)

    def test_untrusted_origins_are_rejected_even_with_valid_token(self):
        for origin in ('http://evil.example', 'http://localhost:5174', 'http://localhost.evil.example:5173', 'https://localhost:5173'):
            with self.subTest(origin=origin):
                client, token = self.client_with_token()
                response = client.patch(f'/api/administration/users/{self.customer.id}/', data='{"role":"hotel_owner"}', content_type='application/json', HTTP_ORIGIN=origin, HTTP_X_CSRFTOKEN=token)
                self.assertEqual(response.status_code, 403)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, 'customer')

    def test_trusted_origins_still_require_matching_csrf_token(self):
        for origin in ('http://127.0.0.1:5173', 'http://localhost:5173'):
            for token_type in ('missing', 'invalid'):
                with self.subTest(origin=origin, token=token_type):
                    client, _ = self.client_with_token()
                    headers = {'HTTP_ORIGIN': origin}
                    if token_type == 'invalid':
                        headers['HTTP_X_CSRFTOKEN'] = 'a' * 32
                    response = client.patch(f'/api/administration/users/{self.customer.id}/', data='{"role":"hotel_owner"}', content_type='application/json', **headers)
                    self.assertEqual(response.status_code, 403)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.role, 'customer')

    def test_same_origin_vite_proxy_request_with_token(self):
        for host in ('localhost', '127.0.0.1'):
            with self.subTest(host=host):
                client = Client(enforce_csrf_checks=True, HTTP_HOST=f'{host}:5173')
                client.force_login(self.admin)
                client.get('/api/auth/session/')
                response = client.patch(f'/api/administration/users/{self.customer.id}/', data='{"role":"hotel_owner"}', content_type='application/json', HTTP_ORIGIN=f'http://{host}:5173', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)
                self.assertEqual(response.status_code, 200)
