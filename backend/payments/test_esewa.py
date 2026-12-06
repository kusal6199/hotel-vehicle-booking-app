import base64
import json
from io import BytesIO
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from bookings.models import Booking
from hotels.models import Hotel, Room
from negotiations.models import Conversation, Offer
from payments import esewa
from payments.models import DemoPayment, EsewaAttempt
from vehicles.models import Vehicle


@override_settings(ESEWA_MERCHANT_CODE='EPAYTEST', ESEWA_SECRET_KEY='test-key', ESEWA_SITE_URL='http://127.0.0.1:5173', ESEWA_CA_BUNDLE='')
class EsewaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('customer')
        cls.other = User.objects.create_user('other')
        owner = User.objects.create_user('owner', role=User.Role.HOTEL_OWNER)
        hotel = Hotel.objects.create(name='Hotel', location='Here', owner=owner)
        cls.room = Room.objects.create(hotel=hotel, name='Room', capacity=2, price_per_night='1234.50')

    def setUp(self):
        now = timezone.now()
        self.booking = Booking.objects.create(customer=self.customer, room=self.room, start_at=now + timedelta(days=1), end_at=now + timedelta(days=2), expires_at=now + timedelta(minutes=15), unit_price='1234.50', total_price='1234.50')
        self.client = APIClient()
        self.client.force_login(self.customer)
        self.start_url = f'/api/bookings/{self.booking.pk}/esewa/start/'

    def start(self):
        response = self.client.post(self.start_url, {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        return response.data, EsewaAttempt.objects.get(booking=self.booking)

    def check_url(self, attempt):
        return f'/api/bookings/esewa/{attempt.transaction_uuid}/check/'

    def response(self, attempt, status='COMPLETE', ref='UAT-REF'):
        return {'product_code': attempt.product_code, 'transaction_uuid': str(attempt.transaction_uuid), 'total_amount': '1234.50', 'status': status, 'ref_id': ref}

    def signed(self, attempt, ref='UAT-REF', total='1,234.50'):
        payload = {'transaction_code': ref, 'status': 'COMPLETE', 'total_amount': total, 'transaction_uuid': str(attempt.transaction_uuid), 'product_code': attempt.product_code, 'signed_field_names': esewa.RESPONSE_FIELDS}
        payload['signature'] = esewa.sign(','.join(f'{key}={payload[key]}' for key in esewa.RESPONSE_FIELDS.split(',')))
        return base64.b64encode(json.dumps(payload).encode()).decode()

    def test_start_uses_snapshot_and_blocks_duplicate_and_alternative_actions(self):
        result, attempt = self.start()
        fields = result['fields']
        self.assertEqual(result['payment_url'], esewa.PAYMENT_URL)
        self.assertEqual(fields['total_amount'], '1234.50')
        self.assertEqual(fields['transaction_uuid'], str(attempt.transaction_uuid))
        self.assertEqual(fields['signature'], esewa.sign(f'total_amount=1234.50,transaction_uuid={attempt.transaction_uuid},product_code=EPAYTEST'))
        self.assertEqual(self.client.post(self.start_url, {}, format='json').status_code, 409)
        self.assertEqual(self.client.post(f'/api/bookings/{self.booking.pk}/demo-payment/', {}, format='json').status_code, 404)
        self.assertEqual(self.client.post(f'/api/bookings/{self.booking.pk}/cancel/', {}, format='json').status_code, 409)
        self.assertFalse(DemoPayment.objects.exists())

    def test_signed_return_and_status_confirm_once(self):
        _, attempt = self.start()
        with patch('payments.esewa.status_response', return_value=self.response(attempt)):
            self.assertEqual(self.client.post(self.check_url(attempt), {'data': self.signed(attempt)}, format='json').data['status'], 'paid')
            self.assertEqual(self.client.post(self.check_url(attempt), {}, format='json').data['status'], 'paid')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.CONFIRMED)
        self.assertEqual(DemoPayment.objects.get(booking=self.booking).method, 'esewa_uat')
        self.assertEqual(DemoPayment.objects.count(), 1)

    def test_bad_signature_never_checks_or_confirms(self):
        _, attempt = self.start()
        payload = json.loads(base64.b64decode(self.signed(attempt)))
        payload['total_amount'] = '1.00'
        tampered = base64.b64encode(json.dumps(payload).encode()).decode()
        with patch('payments.esewa.status_response') as status:
            self.assertEqual(self.client.post(self.check_url(attempt), {'data': tampered}, format='json').status_code, 400)
            status.assert_not_called()
        self.assertFalse(DemoPayment.objects.exists())

    def test_expired_booking_after_success_requires_review(self):
        _, attempt = self.start()
        self.booking.expires_at = timezone.now() - timedelta(seconds=1)
        self.booking.save(update_fields=['expires_at'])
        with patch('payments.esewa.status_response', return_value=self.response(attempt)):
            self.assertEqual(self.client.post(self.check_url(attempt), {}, format='json').data['status'], 'needs_review')
        self.assertFalse(DemoPayment.objects.exists())
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, Booking.Status.RESERVED)

    def test_unavailable_not_found_and_reference_conflict_do_not_confirm(self):
        _, attempt = self.start()
        with patch('payments.esewa.status_response', side_effect=esewa.VerificationError('offline')):
            self.assertEqual(self.client.post(self.check_url(attempt), {}, format='json').data['status'], 'uncertain')
        for provider in [self.response(attempt, 'NOT_FOUND', None), self.response(attempt, 'PENDING', None)]:
            with patch('payments.esewa.status_response', return_value=provider):
                self.assertIn(self.client.post(self.check_url(attempt), {}, format='json').data['status'], ['uncertain', 'pending'])
        with patch('payments.esewa.status_response', return_value=self.response(attempt, ref='DIFFERENT')):
            self.assertEqual(self.client.post(self.check_url(attempt), {'data': self.signed(attempt)}, format='json').data['status'], 'needs_review')
        self.assertFalse(DemoPayment.objects.exists())

    def test_provider_cancellation_and_late_complete_needs_review(self):
        _, attempt = self.start()
        with patch('payments.esewa.status_response', return_value=self.response(attempt, 'CANCELED')):
            self.assertEqual(self.client.post(self.check_url(attempt), {}, format='json').data['status'], 'failed')
        with patch('payments.esewa.status_response', return_value=self.response(attempt)):
            self.assertEqual(self.client.post(self.check_url(attempt), {}, format='json').data['status'], 'needs_review')
        self.assertFalse(DemoPayment.objects.exists())

    def test_scoping_csrf_and_bad_configuration(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.start_url, {}, format='json').status_code, 404)
        self.client.force_login(self.customer)
        with override_settings(ESEWA_MERCHANT_CODE='LIVE'):
            self.assertEqual(self.client.post(self.start_url, {}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.start_url, {'amount': '1'}, format='json').status_code, 400)
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.customer)
        self.assertEqual(csrf_client.post(self.start_url, {}, format='json').status_code, 403)
        _, attempt = self.start()
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.check_url(attempt), {}, format='json').status_code, 404)

    def test_vehicle_fare_cannot_change_after_start(self):
        owner = User.objects.create_user('vehicleowner', role=User.Role.VEHICLE_OWNER)
        vehicle = Vehicle.objects.create(owner=owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        self.booking.room = None; self.booking.vehicle = vehicle; self.booking.road_type = 'road'; self.booking.save(update_fields=['room', 'vehicle', 'road_type'])
        conversation = Conversation.objects.create(booking=self.booking, owner=owner)
        offer = Offer.objects.create(conversation=conversation, sender=owner, amount='100.00')
        self.start()
        self.assertEqual(self.client.post(f'/api/conversations/{conversation.pk}/offers/{offer.pk}/accept/', {}, format='json').status_code, 409)

    def test_status_response_rejects_mismatch_and_accepts_provider_amount(self):
        _, attempt = self.start()
        class ProviderResponse(BytesIO):
            status = 200
        good = self.response(attempt)
        with patch('payments.esewa.urlopen', return_value=ProviderResponse(json.dumps(good).encode())):
            self.assertEqual(esewa.status_response(attempt)['status'], 'COMPLETE')
        good['total_amount'] = '1.00'
        with patch('payments.esewa.urlopen', return_value=ProviderResponse(json.dumps(good).encode())):
            with self.assertRaises(esewa.VerificationError):
                esewa.status_response(attempt)
