from datetime import timedelta
from decimal import Decimal
from threading import Barrier, Thread
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from hotels.models import Hotel, Room
from vehicles.models import Vehicle
from .models import Booking
from .policy import POLICY_VERSION
from .services import Busy, Conflict, reserve


class BookingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.customer = users.create_user('customer', role=User.Role.CUSTOMER)
        cls.other_customer = users.create_user('other', role=User.Role.CUSTOMER)
        cls.hotel_owner = users.create_user('hotel', role=User.Role.HOTEL_OWNER)
        cls.other_hotel_owner = users.create_user('hotel2', role=User.Role.HOTEL_OWNER)
        cls.vehicle_owner = users.create_user('driver', role=User.Role.VEHICLE_OWNER)
        cls.admin = users.create_superuser('admin', password='password')
        cls.hotel = Hotel.objects.create(name='Hotel', location='Here', owner=cls.hotel_owner)
        cls.room = Room.objects.create(hotel=cls.hotel, name='Room', capacity=2, price_per_night='120.00')
        cls.vehicle = Vehicle.objects.create(owner=cls.vehicle_owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100.00', off_road_price_per_day='160.00')

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.customer)
        self.check_in = timezone.localdate() + timedelta(days=3)
        self.hotel_data = {'room_id': self.room.id, 'check_in': str(self.check_in), 'check_out': str(self.check_in + timedelta(days=2)), 'terms_accepted': True, 'terms_version': POLICY_VERSION}
        self.start = timezone.now() + timedelta(days=3)
        self.vehicle_data = {'vehicle_id': self.vehicle.id, 'start_at': self.start.isoformat(), 'end_at': (self.start + timedelta(hours=25)).isoformat(), 'road_type': 'off_road', 'terms_accepted': True, 'terms_version': POLICY_VERSION}

    def test_hotel_pricing_overlap_adjacency_and_server_values(self):
        data = {**self.hotel_data, 'total_price': '0.01', 'status': 'CONFIRMED', 'customer': self.other_customer.id}
        response = self.client.post('/api/bookings/hotel/', data, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        booking = Booking.objects.get(pk=response.data['id'])
        self.assertEqual(booking.customer, self.customer)
        self.assertEqual(booking.total_price, Decimal('240.00'))
        self.assertEqual(booking.status, Booking.Status.RESERVED)
        self.assertEqual(booking.terms_version, POLICY_VERSION)
        self.assertTrue(timezone.is_aware(booking.terms_accepted_at))
        self.assertEqual(timezone.localtime(booking.start_at).hour, 14)
        self.assertEqual(self.client.post('/api/bookings/hotel/', self.hotel_data, format='json').status_code, 409)
        adjacent = {**self.hotel_data, 'check_in': self.hotel_data['check_out'], 'check_out': str(self.check_in + timedelta(days=3))}
        self.assertEqual(self.client.post('/api/bookings/hotel/', adjacent, format='json').status_code, 201)
        self.room.price_per_night = Decimal('999.00'); self.room.save()
        booking.refresh_from_db()
        self.assertEqual(booking.total_price, Decimal('240.00'))

    def test_current_terms_are_required_for_both_booking_types(self):
        policy = self.client.get('/api/bookings/policy/')
        self.assertEqual(policy.status_code, 200)
        self.assertEqual(policy.data['version'], POLICY_VERSION)
        for url, data in (('/api/bookings/hotel/', self.hotel_data), ('/api/bookings/vehicle/', self.vehicle_data)):
            for updates in ({'terms_accepted': False}, {'terms_accepted': 'true'}, {'terms_version': 'old-version'}):
                with self.subTest(url=url, updates=updates):
                    self.assertEqual(self.client.post(url, {**data, **updates}, format='json').status_code, 400)
            missing = {key: value for key, value in data.items() if key != 'terms_accepted'}
            self.assertEqual(self.client.post(url, missing, format='json').status_code, 400)
        self.assertFalse(Booking.objects.exists())
        response = self.client.post('/api/bookings/vehicle/', {**self.vehicle_data, 'terms_accepted_at': '2000-01-01T00:00:00Z'}, format='json')
        self.assertEqual(response.status_code, 201)
        booking = Booking.objects.get(pk=response.data['id'])
        self.assertEqual(booking.terms_version, POLICY_VERSION)
        self.assertGreater(booking.terms_accepted_at.year, 2000)

    def test_legacy_booking_without_terms_remains_readable(self):
        now = timezone.now()
        booking = Booking.objects.create(customer=self.customer, room=self.room, start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100', total_price='100')
        response = self.client.get(f'/api/bookings/{booking.id}/')
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data['terms_version'])
        self.assertIsNone(response.data['terms_accepted_at'])

    def test_vehicle_rate_rounding_overlap_and_naive_datetimes(self):
        response = self.client.post('/api/bookings/vehicle/', self.vehicle_data, format='json')
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data['unit_price'], '160.00')
        self.assertEqual(response.data['total_price'], '320.00')
        self.assertEqual(self.client.post('/api/bookings/vehicle/', self.vehicle_data, format='json').status_code, 409)
        adjacent = {**self.vehicle_data, 'start_at': self.vehicle_data['end_at'], 'end_at': (self.start + timedelta(hours=26)).isoformat(), 'road_type': 'road'}
        result = self.client.post('/api/bookings/vehicle/', adjacent, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data['total_price'], '100.00')
        self.assertEqual(self.client.post('/api/bookings/vehicle/', {**self.vehicle_data, 'start_at': '2026-11-01T10:00:00'}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/bookings/vehicle/', {**self.vehicle_data, 'start_at': '2026-19-99T10:00:00Z'}, format='json').status_code, 400)

    @override_settings(BOOKING_HOLD_MINUTES=15)
    def test_expired_hold_does_not_block_and_command_persists_expiration(self):
        now = timezone.now()
        with patch('bookings.services.timezone.now', return_value=now):
            response = self.client.post('/api/bookings/hotel/', self.hotel_data, format='json')
        booking = Booking.objects.get(pk=response.data['id'])
        self.assertEqual(booking.expires_at, now + timedelta(minutes=15))
        booking.expires_at = now - timedelta(seconds=1); booking.save(update_fields=['expires_at'])
        self.assertEqual(self.client.get(f'/api/bookings/{booking.id}/').data['status'], 'EXPIRED')
        booking.refresh_from_db(); self.assertEqual(booking.status, 'RESERVED')
        response = self.client.post('/api/bookings/hotel/', self.hotel_data, format='json')
        self.assertEqual(response.status_code, 201)
        booking.refresh_from_db(); self.assertEqual(booking.status, 'EXPIRED')
        new = Booking.objects.get(pk=response.data['id']); new.expires_at = now - timedelta(seconds=1); new.save(update_fields=['expires_at'])
        call_command('expire_reservations', verbosity=0)
        new.refresh_from_db(); self.assertEqual(new.status, 'EXPIRED')

    def test_future_duration_and_availability_validation(self):
        for data in ({**self.hotel_data, 'check_out': self.hotel_data['check_in']}, {**self.hotel_data, 'check_in': '2000-01-01', 'check_out': '2000-01-03'}, {**self.hotel_data, 'check_out': str(self.check_in + timedelta(days=366))}):
            self.assertEqual(self.client.post('/api/bookings/hotel/', data, format='json').status_code, 400)
        self.vehicle.is_available = False; self.vehicle.save()
        self.assertEqual(self.client.post('/api/bookings/vehicle/', self.vehicle_data, format='json').status_code, 409)
        self.assertEqual(self.client.post('/api/bookings/hotel/', {**self.hotel_data, 'room_id': 99999}, format='json').status_code, 404)

    def test_confirmed_booking_blocks_even_when_old_hold_elapsed(self):
        result = self.client.post('/api/bookings/hotel/', self.hotel_data, format='json')
        booking = Booking.objects.get(pk=result.data['id'])
        booking.status = Booking.Status.CONFIRMED
        booking.expires_at = timezone.now() - timedelta(minutes=1)
        booking.save(update_fields=['status', 'expires_at'])
        self.assertEqual(self.client.post('/api/bookings/hotel/', self.hotel_data, format='json').status_code, 409)

    @override_settings(BOOKING_HOLD_MINUTES=5)
    def test_hold_ends_at_start_if_start_is_sooner(self):
        now = timezone.now()
        start = now + timedelta(minutes=2)
        data = {**self.vehicle_data, 'start_at': start.isoformat(), 'end_at': (start + timedelta(hours=1)).isoformat()}
        with patch('bookings.services.timezone.now', return_value=now):
            result = self.client.post('/api/bookings/vehicle/', data, format='json')
        self.assertEqual(result.status_code, 201)
        self.assertEqual(Booking.objects.get(pk=result.data['id']).expires_at, start)

    def test_roles_scope_and_no_status_mutation(self):
        response = self.client.post('/api/bookings/hotel/', self.hotel_data, format='json')
        url = f"/api/bookings/{response.data['id']}/"
        self.assertEqual(self.client.patch(url, {'status': 'CONFIRMED'}, format='json').status_code, 405)
        self.client.force_login(self.other_customer)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.hotel_owner)
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post('/api/bookings/hotel/', self.hotel_data, format='json').status_code, 403)
        self.client.force_login(self.other_hotel_owner)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.vehicle_owner)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_booking_history_protects_listings_from_deletion(self):
        self.client.post('/api/bookings/hotel/', self.hotel_data, format='json')
        self.client.post('/api/bookings/vehicle/', self.vehicle_data, format='json')
        self.client.force_login(self.hotel_owner)
        self.assertEqual(self.client.delete(f'/api/hotels/{self.hotel.id}/rooms/{self.room.id}/').status_code, 409)
        self.client.force_login(self.vehicle_owner)
        self.assertEqual(self.client.delete(f'/api/vehicles/{self.vehicle.id}/').status_code, 409)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.delete(f'/api/hotels/{self.hotel.id}/').status_code, 409)

    def test_csrf_is_enforced(self):
        client = APIClient(enforce_csrf_checks=True); client.force_login(self.customer)
        self.assertEqual(client.post('/api/bookings/hotel/', self.hotel_data, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post('/api/bookings/hotel/', self.hotel_data, format='json', HTTP_X_CSRFTOKEN=token).status_code, 201)


class ConcurrentReservationTests(TransactionTestCase):
    def test_simultaneous_reservations_never_both_succeed(self):
        user = get_user_model().objects.create_user('customer', role=User.Role.CUSTOMER)
        owner = get_user_model().objects.create_user('owner', role=User.Role.VEHICLE_OWNER)
        vehicle = Vehicle.objects.create(owner=owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        start = timezone.now() + timedelta(days=3)
        barrier = Barrier(2)
        outcomes = []

        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                reserve(customer=user, kind='vehicle', resource_id=vehicle.pk, start_at=start, end_at=start + timedelta(days=1), road_type='road', terms_accepted=True, terms_version=POLICY_VERSION)
                outcomes.append('created')
            except (Busy, Conflict):
                outcomes.append('rejected')
            finally:
                close_old_connections()

        threads = [Thread(target=worker) for _ in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(sorted(outcomes), ['created', 'rejected'])
        self.assertEqual(Booking.objects.count(), 1)
