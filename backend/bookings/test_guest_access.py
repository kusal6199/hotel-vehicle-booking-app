from django.test import TestCase
from rest_framework.test import APIClient
from accounts.models import User


class GuestBookingAccessTests(TestCase):
    def test_anonymous_and_vendors_cannot_preview_or_reserve(self):
        client = APIClient()
        paths = ['/api/bookings/preview/hotel/', '/api/bookings/preview/vehicle/', '/api/bookings/hotel/', '/api/bookings/vehicle/']
        for path in paths:
            self.assertIn(client.post(path, {}, format='json').status_code, (401, 403))
        for role in (User.Role.HOTEL_OWNER, User.Role.VEHICLE_OWNER):
            client.force_login(User.objects.create_user(f'user_{role}', role=role))
            for path in paths:
                self.assertEqual(client.post(path, {}, format='json').status_code, 403)
