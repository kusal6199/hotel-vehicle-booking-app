from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from hotels.models import Hotel, Room
from .models import Booking


class RoomAvailabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('calendar_customer')
        cls.owner = User.objects.create_user('calendar_owner', role=User.Role.HOTEL_OWNER)
        hotel = Hotel.objects.create(name='Calendar hotel', location='Kathmandu', owner=cls.owner)
        cls.room = Room.objects.create(hotel=hotel, name='Room', capacity=2, price_per_night='100')
        cls.other_room = Room.objects.create(hotel=hotel, name='Other', capacity=2, price_per_night='100')

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(self.customer)
        self.tz = ZoneInfo('Asia/Kathmandu')
        self.now = datetime(2030, 1, 1, 10, tzinfo=self.tz)
        self.url = f'/api/bookings/rooms/{self.room.id}/availability/'

    def booking(self, start, end, status='CONFIRMED', expires=None, room=None):
        return Booking.objects.create(customer=self.customer, room=room or self.room, start_at=datetime(2030, *start, 14, tzinfo=self.tz), end_at=datetime(2030, *end, 14, tzinfo=self.tz), expires_at=expires or self.now + timedelta(minutes=15), status=status, unit_price='100', total_price='100')

    def test_occupied_nights_obey_holds_checkout_and_month_boundaries(self):
        self.booking((1, 30), (2, 3))
        self.booking((2, 5), (2, 7), status='RESERVED')
        self.booking((2, 8), (2, 10), status='RESERVED', expires=self.now - timedelta(seconds=1))
        self.booking((2, 11), (2, 12), status='CANCELLED')
        self.booking((2, 13), (2, 14), room=self.other_room)
        with patch('bookings.views.timezone.now', return_value=self.now):
            response = self.client.get(self.url, {'month': '2030-02'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {'month': '2030-02', 'occupied_nights': ['2030-02-01', '2030-02-02', '2030-02-05', '2030-02-06']})
        self.assertNotIn('customer', str(response.data))

    def test_permissions_validation_and_unavailable_rooms(self):
        self.client.force_authenticate(user=None)
        self.assertIn(self.client.get(self.url, {'month': '2030-02'}).status_code, [401, 403])
        self.client.force_authenticate(self.owner)
        self.assertEqual(self.client.get(self.url, {'month': '2030-02'}).status_code, 403)
        self.client.force_authenticate(self.customer)
        for query in ('', '?month=bad', '?month=2030-13', '?month=9999-12', '?month=2030-02&month=2030-03', '?month=2030-02&other=x'):
            self.assertEqual(self.client.get(self.url + query).status_code, 400)
        self.room.is_available = False
        self.room.save(update_fields=['is_available'])
        self.assertEqual(self.client.get(self.url, {'month': '2030-02'}).status_code, 404)
