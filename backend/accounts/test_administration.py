from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient
from accounts.assignment import save_with_owner
from accounts.models import User
from hotels.models import Hotel
from hotels.serializers import HotelSerializer
from vehicles.models import Vehicle


class AdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.admin = users.create_superuser('admin', password='testpass')
        cls.customer = users.create_user('customer', password='testpass')
        cls.hotel_owner = users.create_user('hotel', role=User.Role.HOTEL_OWNER, email='hotel@example.com')
        cls.vehicle_owner = users.create_user('vehicle', role=User.Role.VEHICLE_OWNER)
        cls.inactive = users.create_user('inactive', role=User.Role.HOTEL_OWNER, is_active=False)
        cls.staff = users.create_user('staff', is_staff=True)

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.admin)
        self.vendor = {'username': 'new_vendor', 'email': 'new@example.com', 'password1': 'a-Secure-46-Password', 'password2': 'a-Secure-46-Password', 'role': 'hotel_owner'}

    def test_create_vendor_hashes_password_and_assigns_only_vendor_roles(self):
        for role in ('hotel_owner', 'vehicle_owner'):
            data = {**self.vendor, 'username': role, 'role': role}
            response = self.client.post('/api/administration/users/', data, format='json')
            self.assertEqual(response.status_code, 201, response.data)
            user = User.objects.get(username=role)
            self.assertTrue(user.check_password(data['password1']))
            self.assertNotEqual(user.password, data['password1'])
            self.assertEqual(user.role, role)
            self.assertFalse(user.is_staff or user.is_superuser)
            self.assertNotIn('password', str(response.data))
        self.assertEqual(self.client.post('/api/administration/users/', {**self.vendor, 'role': 'super_admin'}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/administration/users/', {**self.vendor, 'is_superuser': True}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/administration/users/', {**self.vendor, 'password1': '123', 'password2': '123'}, format='json').status_code, 400)

    def test_only_superusers_can_access_or_modify(self):
        for user in (self.customer, self.hotel_owner, self.vehicle_owner, self.staff):
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/administration/users/').status_code, 403)
            self.assertEqual(self.client.get('/api/administration/users/?role=hotel_owner&eligible=true').status_code, 403)
            self.assertEqual(self.client.get('/api/administration/overview/').status_code, 403)
            self.assertEqual(self.client.post('/api/administration/users/', self.vendor, format='json').status_code, 403)
            self.assertEqual(self.client.patch(f'/api/administration/users/{self.customer.id}/', {'role': 'vehicle_owner'}, format='json').status_code, 403)
        self.assertFalse(User.objects.filter(username='new_vendor').exists())

    def test_lookup_scoped_to_active_correct_role_and_effective_superuser_role(self):
        result = self.client.get('/api/administration/users/?role=hotel_owner&eligible=true').data
        self.assertEqual([u['username'] for u in result], ['hotel'])
        self.assertEqual(self.client.get('/api/administration/users/?role=vehicle_owner&eligible=true').data[0]['username'], 'vehicle')
        self.assertEqual(self.client.get('/api/administration/users/?eligible=true').status_code, 400)
        self.assertEqual(self.client.get('/api/administration/users/?search=HOTEL@').data[0]['username'], 'hotel')
        self.assertEqual(self.client.get('/api/administration/users/?status=inactive').data[0]['username'], 'inactive')
        admin = self.client.get('/api/administration/users/?role=super_admin').data[0]
        self.assertEqual(admin['role'], 'super_admin')
        self.assertNotIn('password', admin)

    def test_role_and_status_change_protects_superusers_and_assigned_listings(self):
        url = f'/api/administration/users/{self.customer.id}/'
        self.assertEqual(self.client.patch(url, {'role': 'vehicle_owner'}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(url, {'is_active': False}, format='json').status_code, 200)
        self.assertEqual(self.client.patch(url, {'is_superuser': True}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/administration/users/{self.admin.id}/', {'is_active': False}, format='json').status_code, 400)
        Hotel.objects.create(name='Hotel', location='Here', owner=self.hotel_owner)
        Vehicle.objects.create(name='Jeep', location='Here', owner=self.vehicle_owner, condition='good', seating_capacity=4, road_price_per_day='10', off_road_price_per_day='20')
        for owner in (self.hotel_owner, self.vehicle_owner):
            self.assertEqual(self.client.patch(f'/api/administration/users/{owner.id}/', {'role': 'customer'}, format='json').status_code, 400)

    def test_csrf_required_for_superuser_writes(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post('/api/administration/users/', self.vendor, format='json').status_code, 403)
        self.assertEqual(client.patch(f'/api/administration/users/{self.customer.id}/', {'role': 'hotel_owner'}, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post('/api/administration/users/', self.vendor, format='json', HTTP_X_CSRFTOKEN=token).status_code, 201)

    def test_owner_lookup_ids_work_with_existing_listing_apis(self):
        hotel_id = self.client.get('/api/administration/users/?role=hotel_owner&eligible=true').data[0]['id']
        response = self.client.post('/api/hotels/', {'name': 'Hotel', 'location': 'Here', 'owner': hotel_id}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['owner_name'], 'hotel')
        vehicle_id = self.client.get('/api/administration/users/?role=vehicle_owner&eligible=true').data[0]['id']
        response = self.client.post('/api/vehicles/', {'name': 'Jeep', 'location': 'Here', 'owner': vehicle_id, 'condition': 'good', 'seating_capacity': 4, 'road_price_per_day': '10.00', 'off_road_price_per_day': '20.00'}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['owner_name'], 'vehicle')

    def test_assignment_rechecks_stale_owner_after_validation(self):
        serializer = HotelSerializer(data={'name': 'Hotel', 'location': 'Here', 'owner': self.hotel_owner.id})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        User.objects.filter(pk=self.hotel_owner.pk).update(is_active=False)
        with self.assertRaises(ValidationError):
            save_with_owner(serializer, serializer.validated_data['owner'], User.Role.HOTEL_OWNER)
        self.assertFalse(Hotel.objects.filter(name='Hotel').exists())
