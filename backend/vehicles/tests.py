from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User
from .models import Vehicle


class VehicleManagementTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings_override = override_settings(MEDIA_ROOT=media.name)
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        users = get_user_model().objects
        self.admin = users.create_superuser('admin', password='password')
        self.owner = users.create_user('owner', password='password', role=User.Role.VEHICLE_OWNER)
        self.other = users.create_user('other', password='password', role=User.Role.VEHICLE_OWNER)
        self.customer = users.create_user('customer', password='password')
        self.hotel_owner = users.create_user('hotel', password='password', role=User.Role.HOTEL_OWNER)
        self.data = {'name': 'Jeep', 'location': 'Pokhara', 'condition': 'good', 'seating_capacity': 4, 'road_price_per_day': '100.00', 'off_road_price_per_day': '150.00'}
        self.vehicle = Vehicle.objects.create(owner=self.owner, **self.data)
        self.other_vehicle = Vehicle.objects.create(owner=self.other, **{**self.data, 'name': 'Van'})
        self.client = APIClient()

    def test_unauthorized_roles_cannot_manage(self):
        self.assertIn(self.client.get('/api/vehicles/').status_code, (401, 403))
        for user in (self.customer, self.hotel_owner):
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/vehicles/').status_code, 403)
            self.assertEqual(self.client.post('/api/vehicles/', self.data, format='json').status_code, 403)

    def test_owner_scope_for_read_update_and_delete(self):
        self.client.force_login(self.other)
        self.assertEqual([v['id'] for v in self.client.get('/api/vehicles/').data], [self.other_vehicle.id])
        url = f'/api/vehicles/{self.vehicle.id}/'
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.patch(url, {'road_price_per_day': '1.00'}, format='json').status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.vehicle.refresh_from_db()
        self.assertEqual(self.vehicle.road_price_per_day, Decimal('100.00'))

    def test_owner_create_update_deactivate_delete_and_no_reassignment(self):
        self.client.force_login(self.owner)
        response = self.client.post('/api/vehicles/', self.data, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        vehicle = Vehicle.objects.get(pk=response.data['id'])
        self.assertEqual(vehicle.owner, self.owner)
        self.assertEqual(self.client.post('/api/vehicles/', {**self.data, 'owner': self.other.id}, format='json').status_code, 400)
        url = f'/api/vehicles/{vehicle.id}/'
        self.assertEqual(self.client.patch(url, {'owner': self.other.id}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'is_available': False, 'road_price_per_day': '110.00'}, format='json').status_code, 200)
        vehicle.refresh_from_db()
        self.assertEqual(vehicle.owner, self.owner)
        self.assertFalse(vehicle.is_available)
        self.assertEqual(vehicle.road_price_per_day, Decimal('110.00'))
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_superuser_create_and_reassign_only_active_vehicle_owners(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post('/api/vehicles/', self.data, format='json').status_code, 400)
        for invalid in (self.customer, self.hotel_owner):
            self.assertEqual(self.client.post('/api/vehicles/', {**self.data, 'owner': invalid.id}, format='json').status_code, 400)
        self.other.is_active = False
        self.other.save()
        self.assertEqual(self.client.post('/api/vehicles/', {**self.data, 'owner': self.other.id}, format='json').status_code, 400)
        self.other.is_active = True
        self.other.save()
        response = self.client.post('/api/vehicles/', {**self.data, 'owner': self.owner.id}, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        url = f"/api/vehicles/{response.data['id']}/"
        self.assertEqual(self.client.patch(url, {'owner': self.other.id}, format='json').status_code, 200)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_validation_and_database_constraints(self):
        self.client.force_login(self.owner)
        for values in ({'seating_capacity': 0}, {'road_price_per_day': '0'}, {'condition': 'bad'}, {'off_road_price_per_day': '100.00'}, {'off_road_price_per_day': '1.001'}):
            self.assertEqual(self.client.post('/api/vehicles/', {**self.data, **values}, format='json').status_code, 400)
        url = f'/api/vehicles/{self.vehicle.id}/'
        self.assertEqual(self.client.patch(url, {'road_price_per_day': '150.00'}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(url, {'off_road_price_per_day': '100.00'}, format='json').status_code, 400)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Vehicle.objects.filter(pk=self.vehicle.pk).update(off_road_price_per_day=Decimal('100.00'))

    def test_images_are_sanitized_and_bad_uploads_rejected(self):
        self.client.force_login(self.owner)
        output = BytesIO()
        Image.new('RGB', (4, 4), 'blue').save(output, format='JPEG')
        url = f'/api/vehicles/{self.vehicle.id}/'
        image = SimpleUploadedFile('photo.jpg', output.getvalue(), content_type='image/jpeg')
        response = self.client.patch(url, {'image': image}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.vehicle.refresh_from_db()
        self.assertTrue(self.vehicle.image.name.startswith('vehicles/'))
        with Image.open(self.vehicle.image.path) as saved:
            self.assertEqual(saved.format, 'PNG')
        for upload in (SimpleUploadedFile('fake.png', b'not an image'), SimpleUploadedFile('big.jpg', b'x' * (5 * 1024 * 1024 + 1))):
            self.assertEqual(self.client.patch(url, {'image': upload}, format='multipart').status_code, 400)

    def test_csrf_is_required_for_session_writes(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post('/api/vehicles/', self.data, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post('/api/vehicles/', self.data, format='json', HTTP_X_CSRFTOKEN=token).status_code, 201)
