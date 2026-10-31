from datetime import timedelta
from decimal import Decimal
from threading import Barrier, Thread

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.models import Booking
from bookings.services import Busy, Conflict
from hotels.models import Hotel, Room
from vehicles.models import Vehicle
from .models import Conversation, Offer
from .services import resolve_offer


class NegotiationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.customer = users.create_user('customer', role=User.Role.CUSTOMER)
        cls.other_customer = users.create_user('other_customer', role=User.Role.CUSTOMER)
        cls.owner = users.create_user('owner', role=User.Role.VEHICLE_OWNER)
        cls.other_owner = users.create_user('other_owner', role=User.Role.VEHICLE_OWNER)
        cls.admin = users.create_superuser('admin', password='password')
        cls.hotel_owner = users.create_user('hotel_owner', role=User.Role.HOTEL_OWNER)
        cls.vehicle = Vehicle.objects.create(owner=cls.owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100.00', off_road_price_per_day='150.00')
        now = timezone.now()
        cls.booking = Booking.objects.create(customer=cls.customer, vehicle=cls.vehicle, road_type='road', start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100.00', total_price='100.00')
        cls.hotel = Hotel.objects.create(name='Hotel', location='Here', owner=cls.hotel_owner)
        cls.room = Room.objects.create(hotel=cls.hotel, name='Room', capacity=1, price_per_night='100.00')
        cls.hotel_booking = Booking.objects.create(customer=cls.customer, room=cls.room, start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100.00', total_price='100.00')

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.customer)
        response = self.client.post('/api/conversations/', {'booking_id': self.booking.id}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.cid = response.data['id']
        self.base = f'/api/conversations/{self.cid}/'

    def test_conversations_are_participant_only_and_idempotent(self):
        self.assertEqual(self.client.post('/api/conversations/', {'booking_id': self.booking.id}, format='json').data['id'], self.cid)
        self.assertEqual(self.client.post('/api/conversations/', {'booking_id': self.hotel_booking.id}, format='json').status_code, 404)
        self.assertEqual(self.client.post(self.base + 'messages/', {'text': 'Hello'}, format='json').status_code, 201)
        for user in (self.other_customer, self.other_owner, self.hotel_owner, self.admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.base).status_code, 404)
            self.assertEqual(self.client.get(self.base + 'messages/').status_code, 404)
            self.assertEqual(self.client.get(self.base + 'offers/').status_code, 404)
            self.assertEqual(self.client.post(self.base + 'messages/', {'text': 'intrude'}, format='json').status_code, 404)
            self.assertEqual(self.client.post(self.base + 'offers/', {'amount': '1.00'}, format='json').status_code, 404)
            self.assertEqual(self.client.post('/api/conversations/', {'booking_id': self.booking.id}, format='json').status_code, 404)
            self.assertEqual(self.client.get('/api/conversations/').data['results'], [])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.base + 'messages/').data['results'][0]['text'], 'Hello')
        self.assertEqual(self.client.post(self.base + 'messages/', {'text': 'Welcome', 'sender': self.other_owner.id}, format='json').data['sender_name'], 'owner')

    def test_counter_accept_updates_server_booking_and_prevents_replay(self):
        offer = self.client.post(self.base + 'offers/', {'amount': '80.00', 'status': 'ACCEPTED'}, format='json')
        self.assertEqual(offer.status_code, 201)
        oid = offer.data['id']
        self.assertEqual(offer.data['status'], 'PENDING')
        self.assertEqual(self.client.post(self.base + f'offers/{oid}/accept/', {}, format='json').status_code, 403)
        self.assertEqual(self.client.post(self.base + 'offers/', {'amount': '70.00'}, format='json').status_code, 409)
        self.client.force_login(self.owner)
        counter = self.client.post(self.base + 'offers/', {'amount': '90.00'}, format='json')
        self.assertEqual(counter.status_code, 201)
        self.assertEqual(Offer.objects.get(pk=oid).status, 'COUNTERED')
        self.assertEqual(self.client.post(self.base + f'offers/{oid}/accept/', {}, format='json').status_code, 409)
        self.client.force_login(self.customer)
        accepted = self.client.post(self.base + f"offers/{counter.data['id']}/accept/", {}, format='json')
        self.assertEqual(accepted.status_code, 200, accepted.data)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.total_price, Decimal('90.00'))
        self.assertEqual(self.booking.unit_price, Decimal('100.00'))
        self.assertEqual(self.booking.status, 'RESERVED')
        self.assertEqual(self.client.post(self.base + f"offers/{counter.data['id']}/accept/", {}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.base + 'offers/', {'amount': '10.00'}, format='json').status_code, 409)
        self.assertEqual(len(self.client.get(self.base + 'offers/').data['results']), 2)

    def test_rejection_and_validation(self):
        for amount in ('0', '-1', '1.001', 'NaN', '1000000000000.00'):
            self.assertEqual(self.client.post(self.base + 'offers/', {'amount': amount}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.base + 'messages/', {'text': '   '}, format='json').status_code, 400)
        self.assertEqual(self.client.post(self.base + 'messages/', {'text': 'x' * 2001}, format='json').status_code, 400)
        offer = self.client.post(self.base + 'offers/', {'amount': '75.00'}, format='json').data
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.base + f"offers/{offer['id']}/reject/", {}, format='json').status_code, 200)
        self.assertEqual(Offer.objects.get(pk=offer['id']).status, 'REJECTED')
        self.booking.refresh_from_db(); self.assertEqual(self.booking.total_price, Decimal('100.00'))
        self.assertEqual(self.client.post(self.base + f"offers/{offer['id']}/reject/", {}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.base + 'offers/', {'amount': '85.00'}, format='json').status_code, 201)

    def test_expired_or_confirmed_booking_cannot_change_fare(self):
        offer = self.client.post(self.base + 'offers/', {'amount': '75.00'}, format='json').data
        self.booking.expires_at = timezone.now() - timedelta(seconds=1)
        self.booking.save(update_fields=['expires_at'])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.base + f"offers/{offer['id']}/accept/", {}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.base + 'offers/', {'amount': '90.00'}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.base + 'messages/', {'text': 'Hold expired'}, format='json').status_code, 201)
        self.booking.expires_at = timezone.now() + timedelta(minutes=5); self.booking.status = 'CONFIRMED'; self.booking.save(update_fields=['expires_at', 'status'])
        self.assertEqual(self.client.post(self.base + f"offers/{offer['id']}/accept/", {}, format='json').status_code, 409)
        self.booking.refresh_from_db(); self.assertEqual(self.booking.total_price, Decimal('100.00'))

    def test_reassignment_keeps_old_history_private_and_closes_old_thread(self):
        self.client.post(self.base + 'messages/', {'text': 'Private'}, format='json')
        self.vehicle.owner = self.other_owner; self.vehicle.save(update_fields=['owner'])
        self.assertEqual(self.client.get(self.base).status_code, 200)
        self.assertFalse(self.client.get(self.base).data['current_owner'])
        self.assertEqual(self.client.post(self.base + 'messages/', {'text': 'No longer open'}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.base + 'offers/', {'amount': '60.00'}, format='json').status_code, 409)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.base).status_code, 404)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get(self.base).status_code, 404)
        new = self.client.post('/api/conversations/', {'booking_id': self.booking.id}, format='json')
        self.assertEqual(new.status_code, 200)
        self.assertNotEqual(new.data['id'], self.cid)
        self.assertEqual(self.client.get(f"/api/conversations/{new.data['id']}/messages/").data['results'], [])

    def test_csrf_on_session_writes(self):
        client = APIClient(enforce_csrf_checks=True); client.force_login(self.customer)
        self.assertEqual(client.post(self.base + 'messages/', {'text': 'Hello'}, format='json').status_code, 403)
        self.assertEqual(client.post(self.base + 'offers/', {'amount': '75.00'}, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.base + 'messages/', {'text': 'Hello'}, format='json', HTTP_X_CSRFTOKEN=token).status_code, 201)
        offer = client.post(self.base + 'offers/', {'amount': '75.00'}, format='json', HTTP_X_CSRFTOKEN=token).data
        client.force_login(self.owner)
        url = self.base + f"offers/{offer['id']}/accept/"
        self.assertEqual(client.post(url, {}, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(url, {}, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_accepted_fare_cannot_be_replaced_after_reassignment(self):
        offer = self.client.post(self.base + 'offers/', {'amount': '80.00'}, format='json').data
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(self.base + f"offers/{offer['id']}/accept/", {}, format='json').status_code, 200)
        self.vehicle.owner = self.other_owner; self.vehicle.save(update_fields=['owner'])
        self.client.force_login(self.other_owner)
        new = self.client.post('/api/conversations/', {'booking_id': self.booking.id}, format='json').data
        self.assertEqual(self.client.post(f"/api/conversations/{new['id']}/offers/", {'amount': '70.00'}, format='json').status_code, 409)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.total_price, Decimal('80.00'))


class ConcurrentOfferTests(TransactionTestCase):
    def test_accept_and_reject_race_cannot_resolve_twice(self):
        customer = get_user_model().objects.create_user('customer', role=User.Role.CUSTOMER)
        owner = get_user_model().objects.create_user('owner', role=User.Role.VEHICLE_OWNER)
        vehicle = Vehicle.objects.create(owner=owner, name='Jeep', location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        booking = Booking.objects.create(customer=customer, vehicle=vehicle, road_type='road', start_at=now + timedelta(days=2), end_at=now + timedelta(days=3), expires_at=now + timedelta(minutes=15), unit_price='100', total_price='100')
        conversation = Conversation.objects.create(booking=booking, owner=owner)
        offer = Offer.objects.create(conversation=conversation, sender=customer, amount='80')
        barrier = Barrier(2)
        outcomes = []

        def worker(accept):
            close_old_connections()
            try:
                barrier.wait(timeout=5)
                result = resolve_offer(owner, conversation.id, offer.id, accept)
                outcomes.append(result.status)
            except (Busy, Conflict):
                outcomes.append('rejected')
            finally:
                close_old_connections()

        threads = [Thread(target=worker, args=(choice,)) for choice in (True, False)]
        for thread in threads: thread.start()
        for thread in threads: thread.join(timeout=10)
        self.assertTrue(all(not thread.is_alive() for thread in threads))
        self.assertEqual(len(outcomes), 2)
        self.assertEqual(outcomes.count('rejected'), 1)
        offer.refresh_from_db(); booking.refresh_from_db()
        self.assertIn(offer.status, ('ACCEPTED', 'REJECTED'))
        self.assertEqual(booking.total_price, Decimal('80') if offer.status == 'ACCEPTED' else Decimal('100'))
