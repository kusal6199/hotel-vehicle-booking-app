from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from bookings.policy import POLICY_VERSION
from hotels.models import Hotel, Room
from vehicles.models import Vehicle


@override_settings(ALLOW_DEMO_PAYMENTS=True)
class CustomerJourneyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.hotel_owner = User.objects.create_user('hotel_owner', password='Hotel-owner-test-729!', role=User.Role.HOTEL_OWNER)
        cls.vehicle_owner = User.objects.create_user('vehicle_owner', password='Vehicle-owner-test-729!', role=User.Role.VEHICLE_OWNER)
        cls.admin = User.objects.create_superuser('admin', password='Admin-test-729!')
        cls.hotel = Hotel.objects.create(name='Hotel', location='Kathmandu', owner=cls.hotel_owner)
        cls.room = Room.objects.create(hotel=cls.hotel, name='Room', capacity=2, price_per_night='3500.00')
        cls.vehicle = Vehicle.objects.create(owner=cls.vehicle_owner, name='Jeep', location='Kathmandu', condition='good', seating_capacity=4, road_price_per_day='4500.00', off_road_price_per_day='7000.00')

    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.client.get('/api/auth/session/')

    def post(self, path, data, client=None):
        client = client or self.client
        return client.post(path, data, format='json', HTTP_X_CSRFTOKEN=client.cookies['csrftoken'].value)

    def register_customer(self):
        result = self.post('/api/auth/register/', {'username': 'visitor', 'password1': 'Visitor-test-729!', 'password2': 'Visitor-test-729!', 'role': 'hotel_owner', 'is_superuser': True})
        self.assertEqual(result.status_code, 201, result.content)
        self.assertEqual(result.json()['user']['role'], 'customer')
        self.assertFalse(User.objects.get(username='visitor').is_staff)

    def test_hotel_registration_preview_payment_and_cancellation_journey(self):
        self.assertEqual(self.client.get('/api/browse/hotels/?location=Kathmandu').data['count'], 1)
        self.assertEqual(self.client.get(f'/api/browse/hotels/{self.hotel.pk}/').data['rooms'][0]['id'], self.room.pk)
        day = timezone.localdate() + timedelta(days=3)
        details = {'room_id': self.room.pk, 'check_in': str(day), 'check_out': str(day + timedelta(days=1)), 'guests': 2}
        self.assertIn(self.post('/api/bookings/preview/hotel/', details).status_code, (401, 403))
        self.register_customer()
        quote = self.post('/api/bookings/preview/hotel/', {**details, 'total_price': '0.01'})
        self.assertEqual(quote.status_code, 200, quote.data)
        self.assertEqual(quote.data['total_price'], '3500.00')
        reservation = {**details, 'terms_accepted': True, 'terms_version': POLICY_VERSION, 'quote_token': quote.data['quote_token'], 'total_price': '0.01'}
        self.assertEqual(self.post('/api/bookings/hotel/', {**reservation, 'terms_accepted': False}).status_code, 400)
        booked = self.post('/api/bookings/hotel/', reservation)
        self.assertEqual(booked.status_code, 201, booked.data)
        self.assertEqual((booked.data['status'], booked.data['total_price']), ('RESERVED', '3500.00'))
        booking_id = booked.data['id']
        self.assertEqual(self.post('/api/bookings/hotel/', reservation).status_code, 409)
        paid = self.post(f'/api/bookings/{booking_id}/demo-payment/', {})
        self.assertEqual((paid.status_code, paid.data['status']), (200, 'CONFIRMED'))
        self.assertEqual(self.post(f'/api/bookings/{booking_id}/demo-payment/', {}).status_code, 409)
        self.assertEqual(self.client.get('/api/bookings/').data['results'][0]['id'], booking_id)
        preview = self.client.get(f'/api/bookings/{booking_id}/cancellation-preview/').data
        self.assertEqual((preview['paid_amount'], preview['fee'], preview['refund']), ('3500.00', '175.00', '3325.00'))
        cancelled = self.post(f'/api/bookings/{booking_id}/cancel/', {})
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual((cancelled.data['status'], cancelled.data['payment']['refund']['amount']), ('CANCELLED', '3325.00'))
        self.assertEqual(self.post(f'/api/bookings/{booking_id}/cancel/', {}).status_code, 409)
        self.assertEqual(self.post('/api/auth/logout/', {}).status_code, 200)
        self.assertIn(self.client.get('/api/bookings/').status_code, (401, 403))

    def test_vehicle_negotiation_payment_completion_review_journey(self):
        self.assertEqual(self.client.get('/api/browse/vehicles/?location=Kathmandu&seats=4').data['count'], 1)
        self.register_customer()
        start = timezone.now() + timedelta(days=3)
        end = start + timedelta(hours=25)
        details = {'vehicle_id': self.vehicle.pk, 'start_at': start.isoformat(), 'end_at': end.isoformat(), 'road_type': 'off_road'}
        quote = self.post('/api/bookings/preview/vehicle/', details)
        self.assertEqual((quote.status_code, quote.data['total_price']), (200, '14000.00'))
        booked = self.post('/api/bookings/vehicle/', {**details, 'terms_accepted': True, 'terms_version': POLICY_VERSION, 'quote_token': quote.data['quote_token']})
        self.assertEqual(booked.status_code, 201, booked.data)
        booking_id = booked.data['id']
        conversation = self.post('/api/conversations/', {'booking_id': booking_id}).data
        base = f"/api/conversations/{conversation['id']}/"
        offer = self.post(base + 'offers/', {'amount': '12000.00'})
        self.assertEqual(offer.status_code, 201)
        owner = APIClient(enforce_csrf_checks=True); owner.get('/api/auth/session/')
        self.assertEqual(self.post('/api/auth/login/', {'username': 'vehicle_owner', 'password': 'Vehicle-owner-test-729!'}, owner).status_code, 200)
        accepted = self.post(base + f"offers/{offer.data['id']}/accept/", {}, owner)
        self.assertEqual(accepted.status_code, 200, accepted.data)
        paid = self.post(f'/api/bookings/{booking_id}/demo-payment/', {})
        self.assertEqual((paid.status_code, paid.data['payment']['amount']), (200, '12000.00'))
        self.assertEqual(self.post(base + 'offers/', {'amount': '10000.00'}).status_code, 409)
        self.assertEqual(self.post(f'/api/bookings/{booking_id}/complete/', {}).status_code, 403)
        admin = APIClient(enforce_csrf_checks=True); admin.get('/api/auth/session/')
        self.assertEqual(self.post('/api/auth/login/', {'username': 'admin', 'password': 'Admin-test-729!'}, admin).status_code, 200)
        self.assertEqual(self.post(f'/api/bookings/{booking_id}/complete/', {}, admin).status_code, 409)
        with patch('django.utils.timezone.now', return_value=end + timedelta(minutes=1)):
            self.assertEqual(self.post(f'/api/bookings/{booking_id}/complete/', {}, admin).status_code, 200)
            review = self.post(f'/api/reviews/bookings/{booking_id}/', {'rating': 5, 'comment': 'A useful demo'}, self.client)
            self.assertEqual(review.status_code, 201, review.data)
            self.assertEqual(self.post(f'/api/reviews/bookings/{booking_id}/', {'rating': 4, 'comment': 'Again'}).status_code, 409)
        public = self.client.get(f'/api/browse/vehicles/{self.vehicle.pk}/').data
        self.assertEqual((public['average_rating'], public['review_count']), (5.0, 1))
        self.assertNotIn('email', self.client.get(f'/api/reviews/vehicles/{self.vehicle.pk}/').data['results'][0])
