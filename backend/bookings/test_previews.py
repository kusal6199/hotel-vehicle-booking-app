from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from bookings.policy import POLICY_VERSION
from hotels.models import Hotel, Room
from vehicles.models import Vehicle
from negotiations.models import Conversation, Offer
from negotiations.services import resolve_offer


@override_settings(ALLOW_DEMO_PAYMENTS=True)
class BookingPreviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.customer = users.create_user('customer', role=User.Role.CUSTOMER)
        cls.other = users.create_user('other', role=User.Role.CUSTOMER)
        hotel_owner = users.create_user('hotel', role=User.Role.HOTEL_OWNER)
        vehicle_owner = users.create_user('driver', role=User.Role.VEHICLE_OWNER)
        hotel = Hotel.objects.create(name='Hotel', location='Pokhara', owner=hotel_owner)
        cls.room = Room.objects.create(hotel=hotel, name='Deluxe', capacity=2, price_per_night='3500.00')
        cls.vehicle = Vehicle.objects.create(owner=vehicle_owner, name='Jeep', location='Pokhara', condition='good', seating_capacity=4, road_price_per_day='100.00', off_road_price_per_day='160.00')

    def setUp(self):
        self.client = APIClient(); self.client.force_login(self.customer)
        day = timezone.localdate() + timedelta(days=3)
        self.hotel_data = {'room_id': self.room.id, 'check_in': str(day), 'check_out': str(day + timedelta(days=1)), 'guests': 2}
        start = timezone.now() + timedelta(days=3)
        self.vehicle_data = {'vehicle_id': self.vehicle.id, 'start_at': start.isoformat(), 'end_at': (start + timedelta(hours=25)).isoformat(), 'road_type': 'off_road'}

    def test_hotel_preview_and_reservation_are_server_calculated(self):
        response = self.client.post('/api/bookings/preview/hotel/', {**self.hotel_data, 'total_price': '0.01'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['total_price'], '3500.00')
        self.assertEqual(response.data['cancellation_fee'], '175.00')
        self.assertEqual(response.data['expected_refund'], '3325.00')
        self.assertEqual(response.data['guests'], 2)
        self.assertFalse(Booking.objects.exists())
        data = {**self.hotel_data, 'terms_accepted': True, 'terms_version': POLICY_VERSION, 'quote_token': response.data['quote_token'], 'total_price': '0.01'}
        result = self.client.post('/api/bookings/hotel/', data, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data['total_price'], '3500.00')
        self.assertEqual(result.data['guests'], 2)
        self.assertEqual(result.data['estimated_cancellation']['refund'], '3325.00')
        self.assertEqual(self.client.post('/api/bookings/preview/hotel/', self.hotel_data, format='json').status_code, 409)

    def test_guest_limits_and_stale_or_tampered_quotes(self):
        self.assertEqual(self.client.post('/api/bookings/preview/hotel/', {**self.hotel_data, 'guests': 3}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/bookings/preview/hotel/', {**self.hotel_data, 'guests': 0}, format='json').status_code, 400)
        quote = self.client.post('/api/bookings/preview/hotel/', self.hotel_data, format='json').data['quote_token']
        consent = {'terms_accepted': True, 'terms_version': POLICY_VERSION}
        self.assertEqual(self.client.post('/api/bookings/hotel/', {**self.hotel_data, **consent, 'guests': 1, 'quote_token': quote}, format='json').status_code, 409)
        self.assertEqual(self.client.post('/api/bookings/hotel/', {**self.hotel_data, **consent, 'quote_token': quote + 'x'}, format='json').status_code, 409)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post('/api/bookings/hotel/', {**self.hotel_data, **consent, 'quote_token': quote}, format='json').status_code, 409)
        self.client.force_login(self.customer)
        self.room.price_per_night = Decimal('4000.00'); self.room.save(update_fields=['price_per_night'])
        self.assertEqual(self.client.post('/api/bookings/hotel/', {**self.hotel_data, **consent, 'quote_token': quote}, format='json').status_code, 409)
        self.assertFalse(Booking.objects.exists())

    def test_vehicle_preview_and_quote_are_rechecked(self):
        response = self.client.post('/api/bookings/preview/vehicle/', self.vehicle_data, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['billing_units'], 2)
        self.assertEqual(response.data['unit_price'], '160.00')
        self.assertEqual(response.data['total_price'], '320.00')
        result = self.client.post('/api/bookings/vehicle/', {**self.vehicle_data, 'terms_accepted': True, 'terms_version': POLICY_VERSION, 'quote_token': response.data['quote_token']}, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        self.assertEqual(result.data['billing_units'], 2)
        self.assertIsNone(result.data['guests'])

    def test_expired_quote_is_rejected(self):
        with patch('django.core.signing.time.time', return_value=1000):
            token = self.client.post('/api/bookings/preview/hotel/', self.hotel_data, format='json').data['quote_token']
        consent = {'terms_accepted': True, 'terms_version': POLICY_VERSION, 'quote_token': token}
        self.assertEqual(self.client.post('/api/bookings/hotel/', {**self.hotel_data, **consent}, format='json').status_code, 409)
        self.assertFalse(Booking.objects.exists())

    def test_receipt_marks_negotiated_fare(self):
        data = {**self.vehicle_data, 'terms_accepted': True, 'terms_version': POLICY_VERSION}
        booking = self.client.post('/api/bookings/vehicle/', data, format='json').data
        conversation = Conversation.objects.create(booking_id=booking['id'], owner=self.vehicle.owner)
        offer = Offer.objects.create(conversation=conversation, sender=self.vehicle.owner, amount='75.25')
        resolve_offer(self.customer, conversation.id, offer.id, True)
        receipt = self.client.get(f"/api/bookings/{booking['id']}/").data
        self.assertTrue(receipt['negotiated'])
        self.assertEqual(receipt['total_price'], '75.25')
        self.assertEqual(receipt['estimated_cancellation']['fee'], '3.76')
        self.assertEqual(receipt['estimated_cancellation']['refund'], '71.49')

    def test_cancellation_preview_is_scoped_and_recalculated(self):
        data = {**self.hotel_data, 'terms_accepted': True, 'terms_version': POLICY_VERSION}
        booking = self.client.post('/api/bookings/hotel/', data, format='json').data
        url = f"/api/bookings/{booking['id']}/cancellation-preview/"
        unpaid = self.client.get(url)
        self.assertEqual(unpaid.status_code, 200)
        self.assertEqual(unpaid.data['fee'], '0.00')
        self.assertEqual(unpaid.data['refund'], '0.00')
        self.client.post(f"/api/bookings/{booking['id']}/demo-payment/", {}, format='json')
        paid = self.client.get(url)
        self.assertEqual(paid.data['paid_amount'], '3500.00')
        self.assertEqual(paid.data['fee'], '175.00')
        self.assertEqual(paid.data['refund'], '3325.00')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.customer)
        result = self.client.post(f"/api/bookings/{booking['id']}/cancel/", {}, format='json')
        self.assertEqual(result.status_code, 200)
        self.assertIsNotNone(result.data['cancelled_at'])
        self.assertEqual(result.data['payment']['refund']['amount'], '3325.00')
        self.assertEqual(self.client.get(url).status_code, 409)

    def test_preview_does_not_bypass_csrf_or_roles(self):
        client = APIClient(enforce_csrf_checks=True); client.force_login(self.customer)
        self.assertEqual(client.post('/api/bookings/preview/hotel/', self.hotel_data, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post('/api/bookings/preview/hotel/', self.hotel_data, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)
        owner = self.vehicle.owner
        self.client.force_login(owner)
        self.assertEqual(self.client.post('/api/bookings/preview/vehicle/', self.vehicle_data, format='json').status_code, 403)
