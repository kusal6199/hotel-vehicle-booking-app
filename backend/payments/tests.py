from datetime import timedelta
from decimal import Decimal
from threading import Barrier, Thread
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from bookings.services import Busy, Conflict
from hotels.models import Hotel, Room
from vehicles.models import Vehicle
from negotiations.models import Conversation, Offer
from negotiations.services import resolve_offer
from .models import DemoPayment, DemoRefund
from .services import cancel, pay


@override_settings(ALLOW_DEMO_PAYMENTS=True)
class DemoPaymentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.customer = users.create_user('customer', role=User.Role.CUSTOMER)
        cls.other = users.create_user('other', role=User.Role.CUSTOMER)
        cls.owner = users.create_user('owner', role=User.Role.VEHICLE_OWNER)
        cls.hotel_owner = users.create_user('hotel_owner', role=User.Role.HOTEL_OWNER)
        cls.admin = users.create_superuser('admin', password='test-password')
        cls.vehicle = Vehicle.objects.create(owner=cls.owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        hotel = Hotel.objects.create(owner=cls.hotel_owner, name='Hotel', location='Here')
        cls.room = Room.objects.create(hotel=hotel, name='Room', capacity=2, price_per_night='100')

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.customer)
        self.now = timezone.now()
        self.booking = Booking.objects.create(customer=self.customer, vehicle=self.vehicle, road_type='road', start_at=self.now + timedelta(days=2), end_at=self.now + timedelta(days=3), expires_at=self.now + timedelta(minutes=15), unit_price='100.00', total_price='89.99')
        self.payment_url = f'/api/bookings/{self.booking.id}/demo-payment/'
        self.cancel_url = f'/api/bookings/{self.booking.id}/cancel/'

    def test_payment_confirms_once_using_server_total(self):
        response = self.client.post(self.payment_url, {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 'CONFIRMED')
        self.assertEqual(response.data['payment']['amount'], '89.99')
        self.assertIsNone(response.data['payment']['refund'])
        self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 409)
        self.assertEqual(DemoPayment.objects.filter(booking=self.booking).count(), 1)
        self.assertEqual(self.client.get(f'/api/bookings/{self.booking.id}/').data['payment']['amount'], '89.99')

    def test_payment_uses_accepted_negotiated_total(self):
        conversation = Conversation.objects.create(booking=self.booking, owner=self.owner)
        offer = Offer.objects.create(conversation=conversation, sender=self.owner, amount='75.25')
        resolve_offer(self.customer, conversation.id, offer.id, True)
        response = self.client.post(self.payment_url, {}, format='json')
        self.assertEqual(response.data['payment']['amount'], '75.25')
        self.assertEqual(response.data['total_price'], '75.25')

    def test_payment_rejects_input_and_ineligible_states(self):
        self.assertEqual(self.client.post(self.payment_url, {'amount': '0.01'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.payment_url, {'card_number': 'not-a-real-card'}, format='json').status_code, 400)
        self.assertFalse(DemoPayment.objects.exists())
        for state in ('CANCELLED', 'COMPLETED', 'EXPIRED', 'CONFIRMED'):
            self.booking.status = state; self.booking.save(update_fields=['status'])
            self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 409)
        self.booking.status = 'RESERVED'; self.booking.expires_at = self.now; self.booking.save(update_fields=['status', 'expires_at'])
        with patch('payments.services.timezone.now', return_value=self.now):
            self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 409)
        self.assertFalse(DemoPayment.objects.exists())

    def test_early_cancellation_deducts_fee_once(self):
        self.client.post(self.payment_url, {}, format='json')
        response = self.client.post(self.cancel_url, {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['status'], 'CANCELLED')
        self.assertEqual(response.data['payment']['refund']['amount'], '85.49')
        self.assertEqual(response.data['payment']['refund']['fee'], '4.50')
        self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 409)
        self.assertEqual(DemoRefund.objects.count(), 1)

    def test_hotel_cancellation_day_before_deducts_five_percent(self):
        booking = Booking.objects.create(customer=self.customer, room=self.room, start_at=self.now + timedelta(days=1), end_at=self.now + timedelta(days=2), expires_at=self.now + timedelta(minutes=15), unit_price='3500.00', total_price='3500.00')
        self.assertEqual(self.client.post(f'/api/bookings/{booking.id}/demo-payment/', {}, format='json').status_code, 200)
        response = self.client.post(f'/api/bookings/{booking.id}/cancel/', {}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['payment']['refund']['fee'], '175.00')
        self.assertEqual(response.data['payment']['refund']['amount'], '3325.00')

    def test_vehicle_cancellation_half_hour_before_start_deducts_five_percent(self):
        self.booking.start_at = self.now + timedelta(minutes=30)
        self.booking.end_at = self.now + timedelta(days=1)
        self.booking.save(update_fields=['start_at', 'end_at'])
        with patch('payments.services.timezone.now', return_value=self.now):
            self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 200)
            response = self.client.post(self.cancel_url, {}, format='json')
        self.assertEqual(response.data['payment']['refund']['fee'], '4.50')
        self.assertEqual(response.data['payment']['refund']['amount'], '85.49')

    def test_existing_completed_refund_is_not_recalculated(self):
        payment = DemoPayment.objects.create(booking=self.booking, amount='89.99')
        refund = DemoRefund.objects.create(payment=payment, amount='89.99', fee='0.00')
        self.booking.status = Booking.Status.CANCELLED
        self.booking.save(update_fields=['status'])
        self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 409)
        refund.refresh_from_db()
        self.assertEqual(refund.amount, Decimal('89.99'))
        self.assertEqual(refund.fee, Decimal('0.00'))
        self.assertEqual(DemoRefund.objects.count(), 1)

    def test_final_hour_boundary_and_rounding(self):
        self.booking.start_at = self.now + timedelta(hours=1)
        self.booking.end_at = self.now + timedelta(days=1)
        self.booking.total_price = Decimal('0.10')
        self.booking.save(update_fields=['start_at', 'end_at', 'total_price'])
        with patch('payments.services.timezone.now', return_value=self.now):
            self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 200)
            response = self.client.post(self.cancel_url, {}, format='json')
        self.assertEqual(response.data['payment']['refund']['fee'], '0.01')
        self.assertEqual(response.data['payment']['refund']['amount'], '0.09')

    def test_more_than_one_hour_before_start_deducts_fee(self):
        self.booking.start_at = self.now + timedelta(hours=1, microseconds=1)
        self.booking.end_at = self.now + timedelta(days=1)
        self.booking.save(update_fields=['start_at', 'end_at'])
        with patch('payments.services.timezone.now', return_value=self.now):
            self.client.post(self.payment_url, {}, format='json')
            response = self.client.post(self.cancel_url, {}, format='json')
        self.assertEqual(response.data['payment']['refund']['amount'], '85.49')
        self.assertEqual(response.data['payment']['refund']['fee'], '4.50')

    def test_cancellation_at_start_is_rejected(self):
        self.client.post(self.payment_url, {}, format='json')
        self.booking.start_at = self.now; self.booking.save(update_fields=['start_at'])
        with patch('payments.services.timezone.now', return_value=self.now):
            self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 409)
        self.assertFalse(DemoRefund.objects.exists())
        self.booking.refresh_from_db(); self.assertEqual(self.booking.status, 'CONFIRMED')

    def test_cancellation_one_microsecond_before_start_is_allowed(self):
        self.client.post(self.payment_url, {}, format='json')
        self.booking.start_at = self.now + timedelta(microseconds=1)
        self.booking.save(update_fields=['start_at'])
        with patch('payments.services.timezone.now', return_value=self.now):
            response = self.client.post(self.cancel_url, {}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['payment']['refund']['fee'], '4.50')
        self.assertEqual(response.data['payment']['refund']['amount'], '85.49')

    def test_unpaid_cancel_has_no_refund_and_releases_reservation(self):
        response = self.client.post(self.cancel_url, {}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['status'], 'CANCELLED')
        self.assertIsNone(response.data['payment'])
        self.assertFalse(DemoPayment.objects.exists())
        self.assertFalse(DemoRefund.objects.exists())
        self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 409)

    def test_hotel_payment_and_unpaid_expired_cancel(self):
        booking = Booking.objects.create(customer=self.customer, room=self.room, start_at=self.now + timedelta(days=2), end_at=self.now + timedelta(days=3), expires_at=self.now + timedelta(minutes=15), unit_price='100.00', total_price='100.00')
        self.assertEqual(self.client.post(f'/api/bookings/{booking.id}/demo-payment/', {}, format='json').status_code, 200)
        self.booking.expires_at = self.now - timedelta(seconds=1); self.booking.save(update_fields=['expires_at'])
        self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 409)

    def test_only_booking_customer_may_pay_or_cancel(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 404)
        self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 404)
        for user in (self.owner, self.hotel_owner, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.post(self.payment_url, {}, format='json').status_code, 403)
            self.assertEqual(self.client.post(self.cancel_url, {}, format='json').status_code, 403)
        self.assertFalse(DemoPayment.objects.exists())

    def test_service_rechecks_customer_role_and_status_under_lock(self):
        for values in ({'role': User.Role.VEHICLE_OWNER}, {'is_active': False}, {'is_superuser': True}):
            User.objects.filter(pk=self.customer.pk).update(role=User.Role.CUSTOMER, is_active=True, is_superuser=False)
            User.objects.filter(pk=self.customer.pk).update(**values)
            with self.assertRaises(PermissionDenied):
                pay(self.customer, self.booking.id)
            with self.assertRaises(PermissionDenied):
                cancel(self.customer, self.booking.id)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'RESERVED')
        self.assertFalse(DemoPayment.objects.exists())

    def test_csrf_required_for_both_actions(self):
        client = APIClient(enforce_csrf_checks=True); client.force_login(self.customer)
        self.assertEqual(client.post(self.payment_url, {}, format='json').status_code, 403)
        self.assertEqual(client.post(self.cancel_url, {}, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.payment_url, {}, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)
        self.assertEqual(client.post(self.cancel_url, {}, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_failed_status_update_rolls_back_payment_and_refund(self):
        with patch.object(Booking, 'save', side_effect=RuntimeError('simulated failure')):
            with self.assertRaises(RuntimeError):
                pay(self.customer, self.booking.id)
        self.assertFalse(DemoPayment.objects.exists())
        self.booking.refresh_from_db(); self.assertEqual(self.booking.status, 'RESERVED')
        pay(self.customer, self.booking.id)
        with patch.object(Booking, 'save', side_effect=RuntimeError('simulated failure')):
            with self.assertRaises(RuntimeError):
                cancel(self.customer, self.booking.id)
        self.assertFalse(DemoRefund.objects.exists())
        self.booking.refresh_from_db(); self.assertEqual(self.booking.status, 'CONFIRMED')


class ConcurrentPaymentTests(TransactionTestCase):
    def test_payment_racing_offer_acceptance_never_charges_stale_total(self):
        customer = get_user_model().objects.create_user('customer', role=User.Role.CUSTOMER)
        owner = get_user_model().objects.create_user('owner', role=User.Role.VEHICLE_OWNER)
        vehicle = Vehicle.objects.create(owner=owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        booking = Booking.objects.create(customer=customer, vehicle=vehicle, road_type='road', start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100', total_price='100')
        conversation = Conversation.objects.create(booking=booking, owner=owner)
        offer = Offer.objects.create(conversation=conversation, sender=owner, amount='75.25')
        barrier = Barrier(2)
        outcomes = []

        def worker(action):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                if action == 'pay':
                    pay(customer, booking.id)
                else:
                    resolve_offer(customer, conversation.id, offer.id, True)
                outcomes.append(action)
            except (Busy, Conflict):
                outcomes.append('rejected')
            finally:
                close_old_connections()

        threads = [Thread(target=worker, args=(action,)) for action in ('pay', 'accept')]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(len(outcomes), 2)
        booking.refresh_from_db(); offer.refresh_from_db()
        payment = DemoPayment.objects.filter(booking=booking).first()
        if payment:
            self.assertEqual(booking.status, 'CONFIRMED')
            self.assertEqual(payment.amount, booking.total_price)
        if offer.status == Offer.Status.ACCEPTED:
            self.assertEqual(booking.total_price, Decimal('75.25'))
            if payment:
                self.assertEqual(payment.amount, Decimal('75.25'))
        else:
            self.assertEqual(booking.total_price, Decimal('100.00'))

    def test_simultaneous_payments_do_not_duplicate(self):
        customer = get_user_model().objects.create_user('customer', role=User.Role.CUSTOMER)
        owner = get_user_model().objects.create_user('owner', role=User.Role.VEHICLE_OWNER)
        vehicle = Vehicle.objects.create(owner=owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        booking = Booking.objects.create(customer=customer, vehicle=vehicle, road_type='road', start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100', total_price='100')
        barrier = Barrier(2)
        outcomes = []

        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                pay(customer, booking.id)
                outcomes.append('paid')
            except (Busy, Conflict):
                outcomes.append('rejected')
            finally:
                close_old_connections()

        threads = [Thread(target=worker) for _ in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(sorted(outcomes), ['paid', 'rejected'])
        self.assertEqual(DemoPayment.objects.count(), 1)
        booking.refresh_from_db(); self.assertEqual(booking.status, 'CONFIRMED')

    def test_simultaneous_cancellations_do_not_duplicate_refunds(self):
        customer = get_user_model().objects.create_user('customer', role=User.Role.CUSTOMER)
        owner = get_user_model().objects.create_user('owner', role=User.Role.VEHICLE_OWNER)
        vehicle = Vehicle.objects.create(owner=owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        booking = Booking.objects.create(customer=customer, vehicle=vehicle, road_type='road', start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100', total_price='100')
        pay(customer, booking.id)
        barrier = Barrier(2)
        outcomes = []

        def worker():
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                cancel(customer, booking.id)
                outcomes.append('cancelled')
            except (Busy, Conflict):
                outcomes.append('rejected')
            finally:
                close_old_connections()

        threads = [Thread(target=worker) for _ in range(2)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(sorted(outcomes), ['cancelled', 'rejected'])
        self.assertEqual(DemoRefund.objects.count(), 1)
        booking.refresh_from_db(); self.assertEqual(booking.status, 'CANCELLED')
