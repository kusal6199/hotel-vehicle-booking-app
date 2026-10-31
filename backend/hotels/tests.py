from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from .models import Hotel, Room

User = get_user_model()


def image_file(name='photo.jpg'):
    output = BytesIO()
    Image.new('RGB', (4, 4), 'red').save(output, format='JPEG')
    return SimpleUploadedFile(name, output.getvalue(), content_type='image/jpeg')


class HotelManagementTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.admin = User.objects.create_superuser('admin', password='password')
        self.owner = User.objects.create_user('owner', password='password', role=User.Role.HOTEL_OWNER)
        self.other = User.objects.create_user('other', password='password', role=User.Role.HOTEL_OWNER)
        self.customer = User.objects.create_user('customer', password='password')
        self.hotel = Hotel.objects.create(name='Hotel', location='Kathmandu', owner=self.owner)
        self.other_hotel = Hotel.objects.create(name='Other', location='Pokhara', owner=self.other)
        self.room = Room.objects.create(hotel=self.hotel, name='Room', capacity=2, price_per_night='100.00')
        self.client = APIClient()

    def login(self, user):
        self.client.force_login(user)

    def test_anonymous_customers_and_other_roles_denied(self):
        self.assertIn(self.client.get('/api/hotels/').status_code, (401, 403))
        self.login(self.customer)
        self.assertEqual(self.client.get('/api/hotels/').status_code, 403)
        self.assertEqual(self.client.get(f'/api/hotels/{self.hotel.pk}/rooms/').status_code, 403)
        vehicle = User.objects.create_user('vehicle', role=User.Role.VEHICLE_OWNER)
        self.login(vehicle)
        self.assertEqual(self.client.get('/api/hotels/').status_code, 403)

    def test_owner_is_scoped_for_every_operation(self):
        self.login(self.other)
        self.assertEqual([h['id'] for h in self.client.get('/api/hotels/').data], [self.other_hotel.id])
        for method, url, data in [
            ('get', f'/api/hotels/{self.hotel.pk}/', None),
            ('patch', f'/api/hotels/{self.hotel.pk}/', {'name': 'Attack'}),
            ('delete', f'/api/hotels/{self.hotel.pk}/', None),
            ('get', f'/api/hotels/{self.hotel.pk}/rooms/', None),
            ('post', f'/api/hotels/{self.hotel.pk}/rooms/', {'name': 'Attack', 'capacity': 1, 'price_per_night': '10.00'}),
            ('patch', f'/api/hotels/{self.hotel.pk}/rooms/{self.room.pk}/', {'price_per_night': '0.01'}),
            ('delete', f'/api/hotels/{self.hotel.pk}/rooms/{self.room.pk}/', None),
            ('patch', f'/api/hotels/{self.other_hotel.pk}/rooms/{self.room.pk}/', {'price_per_night': '0.01'}),
        ]:
            response = getattr(self.client, method)(url, data, format='json') if data is not None else getattr(self.client, method)(url)
            self.assertEqual(response.status_code, 404, (method, url, response.data))
        self.room.refresh_from_db()
        self.assertEqual(str(self.room.price_per_night), '100.00')

    def test_owner_cannot_create_delete_or_reassign_hotels(self):
        self.login(self.owner)
        self.assertEqual(self.client.post('/api/hotels/', {'name': 'New', 'location': 'Here', 'owner': self.owner.id}, format='json').status_code, 403)
        self.assertEqual(self.client.delete(f'/api/hotels/{self.hotel.id}/').status_code, 403)
        self.assertEqual(self.client.patch(f'/api/hotels/{self.hotel.id}/', {'owner': self.other.id}, format='json').status_code, 403)
        self.assertEqual(self.client.patch(f'/api/hotels/{self.hotel.id}/', {'name': 'Changed'}, format='json').status_code, 403)
        self.hotel.refresh_from_db()
        self.assertEqual(self.hotel.owner, self.owner)

    def test_admin_creates_and_reassigns_only_active_hotel_owners(self):
        self.login(self.admin)
        data = {'name': 'New', 'location': 'Chitwan', 'owner': self.owner.id}
        response = self.client.post('/api/hotels/', data, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        hotel_id = response.data['id']
        self.assertEqual(self.client.patch(f'/api/hotels/{hotel_id}/', {'owner': self.customer.id}, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'/api/hotels/{hotel_id}/', {'owner': self.other.id}, format='json').status_code, 200)
        self.login(self.owner)
        self.assertEqual(self.client.get(f'/api/hotels/{hotel_id}/').status_code, 404)
        self.login(self.other)
        self.assertEqual(self.client.get(f'/api/hotels/{hotel_id}/').status_code, 200)
        self.login(self.admin)
        self.assertEqual(self.client.delete(f'/api/hotels/{hotel_id}/').status_code, 204)

    def test_room_create_update_validate_and_delete(self):
        self.login(self.owner)
        url = f'/api/hotels/{self.hotel.id}/rooms/'
        data = {'name': 'Suite', 'capacity': 3, 'price_per_night': '123.45', 'hotel': self.other_hotel.id}
        response = self.client.post(url, data, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        room_id = response.data['id']
        self.assertEqual(Room.objects.get(pk=room_id).hotel, self.hotel)
        self.assertEqual(self.client.post(url, data, format='json').status_code, 400)
        for invalid in ({'capacity': 0}, {'price_per_night': '-1'}, {'price_per_night': '1.001'}):
            self.assertEqual(self.client.patch(f'{url}{room_id}/', invalid, format='json').status_code, 400)
        self.assertEqual(self.client.patch(f'{url}{room_id}/', {'is_available': False, 'price_per_night': '200.25'}, format='json').status_code, 200)
        room = Room.objects.get(pk=room_id)
        self.assertFalse(room.is_available)
        self.assertEqual(str(room.price_per_night), '200.25')
        self.assertEqual(self.client.delete(f'{url}{room_id}/').status_code, 204)

    def test_safe_image_uploads_and_invalid_files(self):
        self.login(self.owner)
        hotel_url = f'/api/hotels/{self.hotel.pk}/'
        response = self.client.patch(hotel_url, {'image': image_file('../../bad.jpg')}, format='multipart')
        self.assertEqual(response.status_code, 200, response.data)
        self.hotel.refresh_from_db()
        self.assertTrue(self.hotel.image.name.startswith('hotels/'))
        self.assertTrue(self.hotel.image.name.endswith('.png'))
        with Image.open(self.hotel.image.path) as image:
            self.assertEqual(image.format, 'PNG')
        room_url = f'/api/hotels/{self.hotel.pk}/rooms/{self.room.pk}/'
        self.assertEqual(self.client.patch(room_url, {'image': image_file()}, format='multipart').status_code, 200)
        for upload in (SimpleUploadedFile('fake.jpg', b'not an image', content_type='image/jpeg'), SimpleUploadedFile('big.png', b'x' * (5 * 1024 * 1024 + 1), content_type='image/png')):
            self.assertEqual(self.client.patch(hotel_url, {'image': upload}, format='multipart').status_code, 400)

    def test_csrf_enforced_for_session_writes(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.owner)
        response = client.post(f'/api/hotels/{self.hotel.pk}/rooms/', {'name': 'New', 'capacity': 1, 'price_per_night': '50.00'}, format='json')
        self.assertEqual(response.status_code, 403)
        client.get('/api/auth/session/')
        csrf = client.cookies['csrftoken'].value
        response = client.post(f'/api/hotels/{self.hotel.pk}/rooms/', {'name': 'New', 'capacity': 1, 'price_per_night': '50.00'}, format='json', HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 201, response.data)
