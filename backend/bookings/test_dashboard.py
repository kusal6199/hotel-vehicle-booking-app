from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from bookings.models import Booking
from hotels.models import Hotel, Room
from vehicles.models import Vehicle


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('customer')
        cls.other = User.objects.create_user('other')
        cls.hotel_owner = User.objects.create_user('hotel_owner', role=User.Role.HOTEL_OWNER)
        cls.other_hotel_owner = User.objects.create_user('other_hotel', role=User.Role.HOTEL_OWNER)
        cls.vehicle_owner = User.objects.create_user('vehicle_owner', role=User.Role.VEHICLE_OWNER)
        cls.other_vehicle_owner = User.objects.create_user('other_vehicle', role=User.Role.VEHICLE_OWNER)
        cls.admin = User.objects.create_superuser('admin', password='test-password')
        hotel = Hotel.objects.create(name='Hotel', location='Kathmandu', owner=cls.hotel_owner)
        cls.room = Room.objects.create(hotel=hotel, name='Room', capacity=2, price_per_night='100')
        cls.vehicle = Vehicle.objects.create(name='Jeep', owner=cls.vehicle_owner, location='Kathmandu', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        shared = {'start_at': now + timedelta(days=2), 'end_at': now + timedelta(days=3), 'expires_at': now + timedelta(minutes=10), 'unit_price': '100', 'total_price': '100'}
        cls.hotel_booking = Booking.objects.create(customer=cls.customer, room=cls.room, status='CONFIRMED', **shared)
        cls.vehicle_booking = Booking.objects.create(customer=cls.customer, vehicle=cls.vehicle, road_type='road', status='RESERVED', **shared)
        cls.expired = Booking.objects.create(customer=cls.other, room=cls.room, status='RESERVED', **{**shared, 'expires_at': now - timedelta(minutes=1)})

    def test_customer_and_vendor_scope_and_expired_counts(self):
        client = APIClient()
        for user, count, names in [(self.customer, 2, {'Hotel: Room', 'Jeep'}), (self.other, 1, {'Hotel: Room'}), (self.hotel_owner, 2, {'Hotel: Room'}), (self.vehicle_owner, 1, {'Jeep'}), (self.other_hotel_owner, 0, set()), (self.other_vehicle_owner, 0, set()), (self.admin, 3, {'Hotel: Room', 'Jeep'})]:
            client.force_login(user)
            result = client.get('/api/bookings/dashboard/')
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.data['summary']['total'], count)
            self.assertEqual({row['resource_name'] for row in result.data['recent']}, names)
        client.force_login(self.hotel_owner)
        summary = client.get('/api/bookings/dashboard/').data['summary']
        self.assertEqual((summary['confirmed'], summary['expired'], summary['reserved'], summary['upcoming']), (1, 1, 0, 1))
        self.expired.refresh_from_db()
        self.assertEqual(self.expired.status, 'RESERVED')

    def test_recent_limited_and_unauthenticated_access_denied(self):
        client = APIClient()
        self.assertIn(client.get('/api/bookings/dashboard/').status_code, (401, 403))
        for _ in range(7):
            Booking.objects.create(customer=self.customer, room=self.room, start_at=self.hotel_booking.start_at, end_at=self.hotel_booking.end_at, expires_at=self.hotel_booking.expires_at, unit_price='100', total_price='100', status='CANCELLED')
        client.force_login(self.customer)
        response = client.get('/api/bookings/dashboard/')
        self.assertEqual(response.data['summary']['total'], 9)
        self.assertEqual(len(response.data['recent']), 5)
        self.assertEqual(response.data['summary']['cancelled'], 7)

    def test_overview_counts_are_superuser_only(self):
        client = APIClient(); client.force_login(self.customer)
        self.assertEqual(client.get('/api/administration/overview/').status_code, 403)
        client.force_login(self.admin)
        data = client.get('/api/administration/overview/').data
        self.assertEqual(data['customers'], 2)
        self.assertEqual(data['available_rooms'], 1)
        self.assertEqual(data['reservations'], 3)
