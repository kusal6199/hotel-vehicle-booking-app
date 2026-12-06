from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from bookings.policy import POLICY_VERSION
from hotels.models import Hotel, Room
from payments import esewa
from payments.models import DemoPayment, EsewaAttempt
from vehicles.models import Vehicle


@override_settings(ESEWA_MERCHANT_CODE='EPAYTEST', ESEWA_SECRET_KEY='test-key', ESEWA_SITE_URL='http://127.0.0.1:5173')
class CheckoutTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('checkout_customer')
        cls.other = User.objects.create_user('checkout_other')
        hotel_owner = User.objects.create_user('checkout_hotel_owner', role=User.Role.HOTEL_OWNER)
        vehicle_owner = User.objects.create_user('checkout_vehicle_owner', role=User.Role.VEHICLE_OWNER)
        hotel = Hotel.objects.create(name='Hotel', location='Here', owner=hotel_owner)
        cls.room = Room.objects.create(hotel=hotel, name='Room', capacity=2, price_per_night='100')
        cls.vehicle = Vehicle.objects.create(owner=vehicle_owner, name='Car', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.customer)
        day = timezone.localdate() + timedelta(days=3)
        self.hotel = {'room_id': self.room.pk, 'check_in': str(day), 'check_out': str(day + timedelta(days=2)), 'guests': 2}
        start = timezone.now() + timedelta(days=3)
        self.vehicle_data = {'vehicle_id': self.vehicle.pk, 'start_at': start.isoformat(), 'end_at': (start + timedelta(days=1)).isoformat(), 'road_type': 'road'}

    def quote(self, kind, data):
        response = self.client.post(f'/api/bookings/preview/{kind}/', data, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        return {**data, 'quote_token': response.data['quote_token'], 'terms_accepted': True, 'terms_version': POLICY_VERSION}

    def test_hotel_checkout_creates_one_hold_and_payment_attempt_using_server_total(self):
        data = self.quote('hotel', self.hotel)
        result = self.client.post('/api/bookings/checkout/hotel/', {**data, 'total_price': '1.00'}, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        booking = Booking.objects.get(pk=result.data['booking_id'])
        attempt = EsewaAttempt.objects.get(booking=booking)
        self.assertEqual((booking.status, str(booking.total_price), str(attempt.amount)), ('RESERVED', '200.00', '200.00'))
        self.assertEqual(result.data['payment_url'], esewa.PAYMENT_URL)
        self.assertEqual(result.data['fields']['total_amount'], '200.00')
        self.assertFalse(DemoPayment.objects.exists())
        self.assertEqual(self.client.post('/api/bookings/checkout/hotel/', data, format='json').status_code, 409)

    def test_vehicle_checkout_and_verified_status_confirms_once(self):
        data = self.quote('vehicle', self.vehicle_data)
        result = self.client.post('/api/bookings/checkout/vehicle/', data, format='json')
        self.assertEqual(result.status_code, 201, result.data)
        attempt = EsewaAttempt.objects.get(booking_id=result.data['booking_id'])
        status_data = {'product_code': attempt.product_code, 'transaction_uuid': str(attempt.transaction_uuid), 'total_amount': str(attempt.amount), 'status': 'COMPLETE', 'ref_id': 'CHECKOUT-REF'}
        with patch('payments.esewa.status_response', return_value=status_data):
            response = self.client.post(f'/api/bookings/esewa/{attempt.transaction_uuid}/check/', {}, format='json')
        self.assertEqual(response.data['status'], 'paid')
        self.assertEqual(Booking.objects.get(pk=attempt.booking_id).status, 'CONFIRMED')
        self.assertEqual(DemoPayment.objects.get(booking_id=attempt.booking_id).method, 'esewa_uat')

    def test_payment_start_failure_rolls_back_the_hold(self):
        data = self.quote('hotel', self.hotel)
        with patch('payments.esewa.initiate', side_effect=esewa.VerificationError('Unavailable')):
            self.assertEqual(self.client.post('/api/bookings/checkout/hotel/', data, format='json').status_code, 400)
        self.assertFalse(Booking.objects.exists())
        self.assertFalse(EsewaAttempt.objects.exists())

    def test_checkout_requires_quote_consent_csrf_and_customer(self):
        data = self.quote('hotel', self.hotel)
        self.assertEqual(self.client.post('/api/bookings/checkout/hotel/', {**data, 'quote_token': ''}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/bookings/checkout/hotel/', {**data, 'terms_accepted': False}, format='json').status_code, 400)
        csrf = APIClient(enforce_csrf_checks=True)
        csrf.force_login(self.customer)
        self.assertEqual(csrf.post('/api/bookings/checkout/hotel/', data, format='json').status_code, 403)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post('/api/bookings/checkout/hotel/', data, format='json').status_code, 409)
        self.assertFalse(Booking.objects.exists())

    def test_demo_payment_cannot_confirm_a_booking(self):
        booking = Booking.objects.create(customer=self.customer, room=self.room, start_at=timezone.now() + timedelta(days=2), end_at=timezone.now() + timedelta(days=3), expires_at=timezone.now() + timedelta(minutes=15), unit_price='100', total_price='100')
        self.assertEqual(self.client.post(f'/api/bookings/{booking.pk}/demo-payment/', {}, format='json').status_code, 404)
        booking.refresh_from_db()
        self.assertEqual(booking.status, 'RESERVED')
        self.assertFalse(DemoPayment.objects.exists())
