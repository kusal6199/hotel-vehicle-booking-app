import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

User = get_user_model()


class AuthenticationTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.data = {"username": "traveller", "email": "person@example.com", "password1": "a-Strong-42-Passphrase", "password2": "a-Strong-42-Passphrase"}

    def post(self, path, data, csrf=True):
        headers = {"HTTP_X_CSRFTOKEN": self.client.cookies["csrftoken"].value} if csrf else {}
        return self.client.post(path, data=json.dumps(data), content_type="application/json", **headers)

    def token(self):
        return self.client.get('/api/auth/session/')

    def test_csrf_required_for_all_state_changes(self):
        self.token()
        for endpoint in ('register', 'login', 'logout'):
            self.assertEqual(self.post(f'/api/auth/{endpoint}/', self.data, csrf=False).status_code, 403)
        self.assertFalse(User.objects.exists())

    def test_registration_is_customer_even_with_privilege_fields(self):
        self.token()
        self.data.update(role='hotel_owner', is_staff=True, is_superuser=True)
        response = self.post('/api/auth/register/', self.data)
        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username='traveller')
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertTrue(user.check_password(self.data['password1']))
        self.assertEqual(self.client.get('/api/auth/session/').json()['user']['id'], user.pk)
        self.assertEqual(self.client.get('/api/auth/access/hotel_owner/').status_code, 403)
        self.assertTrue(self.client.cookies['sessionid']['httponly'])

    def test_password_validation_and_duplicate_username(self):
        self.token()
        invalid = {**self.data, 'password1': '123', 'password2': '123'}
        self.assertEqual(self.post('/api/auth/register/', invalid).status_code, 400)
        self.assertFalse(User.objects.exists())
        self.assertEqual(self.post('/api/auth/register/', self.data).status_code, 201)
        self.assertEqual(self.post('/api/auth/register/', self.data).status_code, 400)

    def test_login_logout_and_invalid_credentials(self):
        User.objects.create_user(username='traveller', password=self.data['password1'])
        self.token()
        self.assertEqual(self.post('/api/auth/login/', {'username': 'traveller', 'password': 'wrong'}).status_code, 400)
        self.assertEqual(self.client.get('/api/auth/dashboard/').status_code, 401)
        self.assertEqual(self.post('/api/auth/login/', {'username': 'traveller', 'password': self.data['password1']}).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/dashboard/').status_code, 200)
        self.assertEqual(self.post('/api/auth/logout/', {}).status_code, 200)
        self.assertEqual(self.client.get('/api/auth/dashboard/').status_code, 401)

    def test_role_authorization_and_superuser(self):
        self.assertEqual(self.client.get('/api/auth/access/hotel_owner/').status_code, 401)
        owner = User.objects.create_user(username='owner', password='password', role=User.Role.HOTEL_OWNER)
        self.client.force_login(owner)
        self.assertEqual(self.client.get('/api/auth/access/hotel_owner/').status_code, 200)
        self.assertEqual(self.client.get('/api/auth/access/vehicle_owner/').status_code, 403)
        self.assertEqual(self.client.get('/api/auth/access/unknown/').status_code, 404)
        admin = User.objects.create_superuser(username='admin', password='password')
        self.client.force_login(admin)
        self.assertEqual(self.client.get('/api/auth/access/vehicle_owner/').status_code, 200)
        self.assertEqual(self.client.get('/api/auth/session/').json()['user']['role'], 'super_admin')

    def test_invalid_json_is_rejected(self):
        self.token()
        response = self.client.post('/api/auth/register/', data='[', content_type='application/json', HTTP_X_CSRFTOKEN=self.client.cookies['csrftoken'].value)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.post('/api/auth/register/', {**self.data, 'password1': []}).status_code, 400)

    def test_inactive_user_cannot_log_in(self):
        User.objects.create_user(username='inactive', password=self.data['password1'], is_active=False)
        self.token()
        response = self.post('/api/auth/login/', {'username': 'inactive', 'password': self.data['password1']})
        self.assertEqual(response.status_code, 400)
