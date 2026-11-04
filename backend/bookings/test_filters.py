from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from bookings.models import Booking
from hotels.models import Hotel, Room
from vehicles.models import Vehicle


class BookingFilterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('customer')
        cls.other = User.objects.create_user('other')
        cls.hotel_owner = User.objects.create_user('owner', role=User.Role.HOTEL_OWNER)
        cls.other_owner = User.objects.create_user('other_owner', role=User.Role.HOTEL_OWNER)
        cls.vehicle_owner = User.objects.create_user('driver', role=User.Role.VEHICLE_OWNER)
        cls.admin = User.objects.create_superuser('admin', password='test-password')
        cls.hotel = Hotel.objects.create(name='Thamel Hotel', location='Kathmandu', owner=cls.hotel_owner)
        cls.other_hotel = Hotel.objects.create(name='Other Hotel', location='Kathmandu', owner=cls.other_owner)
        cls.room = Room.objects.create(hotel=cls.hotel, name='Deluxe', capacity=2, price_per_night='100')
        other_room = Room.objects.create(hotel=cls.other_hotel, name='Standard', capacity=2, price_per_night='100')
        cls.vehicle = Vehicle.objects.create(name='Scorpio', owner=cls.vehicle_owner, location='Kathmandu', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        base = {'start_at': now + timedelta(days=2), 'end_at': now + timedelta(days=3), 'expires_at': now + timedelta(minutes=10), 'unit_price': '100', 'total_price': '100'}
        cls.hotel_booking = Booking.objects.create(customer=cls.customer, room=cls.room, status='CONFIRMED', **base)
        cls.expired = Booking.objects.create(customer=cls.customer, room=cls.room, status='RESERVED', **{**base, 'expires_at': now - timedelta(seconds=1)})
        cls.vehicle_booking = Booking.objects.create(customer=cls.customer, vehicle=cls.vehicle, road_type='off_road', status='RESERVED', **base)
        cls.other_booking = Booking.objects.create(customer=cls.other, room=other_room, status='CANCELLED', **{**base, 'start_at': now - timedelta(days=3), 'end_at': now - timedelta(days=2)})

    def setUp(self):
        self.client = APIClient(); self.client.force_login(self.customer)

    def ids(self, **params):
        response = self.client.get('/api/bookings/', params)
        self.assertEqual(response.status_code, 200, response.data)
        return {item['id'] for item in response.data['results']}

    def test_types_search_expiry_and_ownership(self):
        self.assertEqual(self.ids(type='hotel'), {self.hotel_booking.id, self.expired.id})
        self.assertEqual(self.ids(type='vehicle', road_type='off_road'), {self.vehicle_booking.id})
        self.assertEqual(self.ids(status='EXPIRED'), {self.expired.id})
        self.assertEqual(self.ids(status='RESERVED'), {self.vehicle_booking.id})
        self.assertEqual(self.ids(search='DELUXE'), {self.hotel_booking.id, self.expired.id})
        self.assertIn(self.hotel_booking.id, self.ids(search=f'#{self.hotel_booking.id}'))
        self.assertEqual(self.ids(search=str(self.other_booking.id)), set())
        self.assertEqual(self.ids(reference=self.other_booking.id), set())
        self.assertEqual(self.client.get(f'/api/bookings/{self.other_booking.id}/').status_code, 404)
        self.client.force_login(self.hotel_owner)
        self.assertEqual(self.ids(type='hotel', resource_id=self.other_hotel.id), set())
        self.assertEqual(self.ids(type='hotel', room_id=self.room.id), {self.hotel_booking.id, self.expired.id})
        self.client.force_login(self.vehicle_owner)
        self.assertEqual(self.ids(type='vehicle', resource_id=self.vehicle.id), {self.vehicle_booking.id})
        self.client.force_login(self.admin)
        self.assertEqual(self.ids(search=str(self.other_booking.id)), {self.other_booking.id})

    def test_dates_period_order_and_pagination(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.ids(period='past'), {self.other_booking.id})
        self.assertEqual(self.ids(period='upcoming'), {self.hotel_booking.id, self.expired.id, self.vehicle_booking.id})
        date = timezone.localtime(self.hotel_booking.start_at).date().isoformat()
        self.assertEqual(self.ids(date_from=date, date_to=date), {self.hotel_booking.id, self.expired.id, self.vehicle_booking.id})
        recent = self.client.get('/api/bookings/', {'ordering': 'newest'}).data['results']
        old = self.client.get('/api/bookings/', {'ordering': 'oldest'}).data['results']
        self.assertEqual([x['id'] for x in recent], list(reversed([x['id'] for x in old])))
        for _ in range(26):
            Booking.objects.create(customer=self.customer, room=self.room, start_at=self.hotel_booking.start_at, end_at=self.hotel_booking.end_at, expires_at=self.hotel_booking.expires_at, unit_price='100', total_price='100', status='CANCELLED')
        first = self.client.get('/api/bookings/', {'status': 'CANCELLED', 'page': 1}).data
        second = self.client.get('/api/bookings/', {'status': 'CANCELLED', 'page': 2}).data
        self.assertEqual(first['count'], 27)
        self.assertFalse({x['id'] for x in first['results']} & {x['id'] for x in second['results']})
        self.assertEqual(len(first['results']) + len(second['results']), 27)
        self.assertEqual(self.client.get('/api/bookings/dashboard/').status_code, 200)

    def test_kathmandu_date_boundary_and_current_period(self):
        local = datetime(2027, 1, 2, 0, 15, tzinfo=ZoneInfo('Asia/Kathmandu'))
        self.hotel_booking.start_at = local
        self.hotel_booking.end_at = local + timedelta(days=1)
        self.hotel_booking.save(update_fields=['start_at', 'end_at'])
        self.assertEqual(self.ids(date_from='2027-01-02', date_to='2027-01-02'), {self.hotel_booking.id})
        self.assertNotIn(self.hotel_booking.id, self.ids(date_from='2027-01-01', date_to='2027-01-01'))
        self.assertEqual(self.ids(end_from='2027-01-03', end_to='2027-01-03'), {self.hotel_booking.id})
        now = timezone.now()
        self.hotel_booking.start_at = now - timedelta(hours=1)
        self.hotel_booking.end_at = now + timedelta(hours=1)
        self.hotel_booking.save(update_fields=['start_at', 'end_at'])
        self.assertEqual(self.ids(period='current'), {self.hotel_booking.id})

    def test_invalid_filters(self):
        for params in ({'type': 'plane'}, {'status': 'PAID'}, {'date_from': 'bad'}, {'date_from': '2026-05-04', 'date_to': '2026-05-01'}, {'end_from': '2026-05-04', 'end_to': '2026-05-01'}, {'ordering': 'customer'}, {'resource_id': 1}, {'type': 'hotel', 'road_type': 'road'}, {'unknown': 'x'}, {'date_to': '9999-12-31'}, {'reference': '9223372036854775808'}, {'search': 'x' * 101}):
            with self.subTest(params=params):
                self.assertEqual(self.client.get('/api/bookings/', params).status_code, 400)
        self.assertEqual(self.client.get('/api/bookings/?status=RESERVED&status=CONFIRMED').status_code, 400)
