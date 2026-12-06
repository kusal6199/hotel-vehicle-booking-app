from datetime import timedelta
from importlib import import_module
from types import SimpleNamespace
from django.apps import apps
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from bookings.models import Booking
from hotels.models import Hotel, Room
from payments.models import DemoPayment, DemoRefund
from vehicles.models import Vehicle
from .models import Review


class ReviewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('customer', password='test-password')
        cls.other = User.objects.create_user('other')
        cls.hotel_owner = User.objects.create_user('hotel_owner', role=User.Role.HOTEL_OWNER)
        cls.vehicle_owner = User.objects.create_user('vehicle_owner', role=User.Role.VEHICLE_OWNER)
        cls.admin = User.objects.create_superuser('admin', password='test-password')
        cls.hotel = Hotel.objects.create(name='Hotel', location='Kathmandu', owner=cls.hotel_owner)
        cls.room = Room.objects.create(hotel=cls.hotel, name='Standard', capacity=2, price_per_night='100')
        Room.objects.create(hotel=cls.hotel, name='Deluxe', capacity=2, price_per_night='150')
        cls.vehicle = Vehicle.objects.create(name='Jeep', location='Kathmandu', owner=cls.vehicle_owner, condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='200')

    def setUp(self):
        self.client = APIClient()
        now = timezone.now()
        self.booking = Booking.objects.create(customer=self.customer, room=self.room, start_at=now - timedelta(days=2), end_at=now - timedelta(days=1), expires_at=now - timedelta(days=2), unit_price='100', total_price='100', status='CONFIRMED')
        self.payment = DemoPayment.objects.create(booking=self.booking, amount='100')
        self.url = f'/api/reviews/bookings/{self.booking.pk}/'
        self.complete = f'/api/bookings/{self.booking.pk}/complete/'

    def finish(self, booking=None):
        booking = booking or self.booking
        self.client.force_login(self.admin)
        response = self.client.post(f'/api/bookings/{booking.pk}/complete/', {}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.client.force_login(self.customer)

    def test_completion_requires_superuser_payment_and_end(self):
        for user in (self.customer, self.hotel_owner):
            self.client.force_login(user)
            self.assertEqual(self.client.post(self.complete, {}, format='json').status_code, 403)
        self.client.force_login(self.admin)
        self.booking.end_at = timezone.now() + timedelta(hours=1); self.booking.save(update_fields=['end_at'])
        self.assertEqual(self.client.post(self.complete, {}, format='json').status_code, 409)
        self.booking.end_at = timezone.now() - timedelta(hours=1); self.booking.save(update_fields=['end_at'])
        self.payment.delete()
        self.assertEqual(self.client.post(self.complete, {}, format='json').status_code, 409)
        self.payment = DemoPayment.objects.create(booking=self.booking, amount='100')
        DemoRefund.objects.create(payment=self.payment, amount='95', fee='5')
        self.assertEqual(self.client.post(self.complete, {}, format='json').status_code, 409)
        DemoRefund.objects.all().delete()
        self.assertEqual(self.client.post(self.complete, {}, format='json').status_code, 200)
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'COMPLETED')
        self.assertEqual(self.booking.completed_by, self.admin)
        self.assertIsNotNone(self.booking.completed_at)
        self.assertEqual(self.client.post(self.complete, {}, format='json').status_code, 409)

    def test_reviews_require_completed_paid_own_booking_and_valid_fields(self):
        self.client.force_login(self.customer)
        self.booking.end_at = timezone.now() + timedelta(hours=1)
        self.booking.save(update_fields=['end_at'])
        self.assertEqual(self.client.post(self.url, {'rating': 5, 'comment': 'Good'}, format='json').status_code, 409)
        self.booking.end_at = timezone.now() - timedelta(hours=1)
        self.booking.save(update_fields=['end_at'])
        self.finish()
        for data in ({'rating': 0, 'comment': 'Good'}, {'rating': 6, 'comment': 'Good'}, {'rating': 4, 'comment': '  '}, {'rating': 4, 'comment': 'x' * 2001}, {'rating': 4, 'comment': 'Good', 'booking': 1}):
            self.assertEqual(self.client.post(self.url, data, format='json').status_code, 400)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(self.url, {'rating': 4, 'comment': 'Good'}, format='json').status_code, 404)
        self.client.force_login(self.hotel_owner)
        self.assertEqual(self.client.post(self.url, {'rating': 4, 'comment': 'Good'}, format='json').status_code, 403)
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(self.url, {'rating': 4, 'comment': 'Good'}, format='json').status_code, 201)
        self.assertEqual(self.client.post(self.url, {'rating': 4, 'comment': 'Again'}, format='json').status_code, 409)
        self.assertEqual(self.client.patch(self.url, {'rating': 1}, format='json').status_code, 405)
        self.assertEqual(self.client.get(self.url).data['review']['comment'], 'Good')
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_cancelled_and_unpaid_bookings_not_reviewable(self):
        self.client.force_login(self.customer)
        for state in ['CANCELLED', 'RESERVED']:
            self.booking.status = state; self.booking.save(update_fields=['status'])
            self.assertEqual(self.client.post(self.url, {'rating': 5, 'comment': 'Good'}, format='json').status_code, 409)
        self.booking.status = 'COMPLETED'; self.booking.save(update_fields=['status'])
        self.payment.delete()
        self.assertEqual(self.client.post(self.url, {'rating': 5, 'comment': 'Good'}, format='json').status_code, 409)

    def test_public_averages_counts_and_resource_association(self):
        self.finish()
        self.assertEqual(self.client.post(self.url, {'rating': 4, 'comment': 'Hotel review'}, format='json').status_code, 201)
        now = timezone.now()
        another = Booking.objects.create(customer=self.other, room=self.room, start_at=now-timedelta(days=4), end_at=now-timedelta(days=3), expires_at=now-timedelta(days=4), unit_price='100', total_price='100', status='CONFIRMED')
        DemoPayment.objects.create(booking=another, amount='100')
        self.finish(another)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(f'/api/reviews/bookings/{another.pk}/', {'rating': 3, 'comment': 'Another hotel review'}, format='json').status_code, 201)
        booking = Booking.objects.create(customer=self.customer, vehicle=self.vehicle, road_type='road', start_at=now-timedelta(days=3), end_at=now-timedelta(days=1), expires_at=now-timedelta(days=3), unit_price='100', total_price='100', status='CONFIRMED')
        DemoPayment.objects.create(booking=booking, amount='100')
        self.finish(booking)
        self.assertEqual(self.client.post(f'/api/reviews/bookings/{booking.pk}/', {'rating': 2, 'comment': 'Vehicle review'}, format='json').status_code, 201)
        self.client.logout()
        hotel = self.client.get(f'/api/browse/hotels/{self.hotel.pk}/').data
        vehicle = self.client.get(f'/api/browse/vehicles/{self.vehicle.pk}/').data
        self.assertEqual((hotel['average_rating'], hotel['review_count']), (3.5, 2))
        self.assertEqual((vehicle['average_rating'], vehicle['review_count']), (2.0, 1))
        reviews = self.client.get(f'/api/reviews/hotels/{self.hotel.pk}/').data
        self.assertEqual(reviews['count'], 2)
        self.assertEqual({item['comment'] for item in reviews['results']}, {'Hotel review', 'Another hotel review'})
        self.assertNotIn('email', reviews['results'][0])
        self.assertEqual(self.client.get(f'/api/reviews/vehicles/{self.vehicle.pk}/').data['results'][0]['comment'], 'Vehicle review')
        self.assertEqual(self.client.get('/api/reviews/hotels/99999/').status_code, 404)

    def test_review_and_completion_enforce_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(self.complete, {}, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.complete, {}, format='json', HTTP_X_CSRFTOKEN=token).status_code, 200)
        client.force_login(self.customer)
        self.assertEqual(client.post(self.url, {'rating': 5, 'comment': 'Good'}, format='json').status_code, 403)
        client.get('/api/auth/session/')
        token = client.cookies['csrftoken'].value
        self.assertEqual(client.post(self.url, {'rating': 5, 'comment': 'Good'}, format='json', HTTP_X_CSRFTOKEN=token).status_code, 201)

    def test_ended_confirmed_stay_can_review_hotel_and_room_separately(self):
        self.client.force_login(self.customer)
        self.assertTrue(self.client.get(f'/api/bookings/{self.booking.pk}/').data['review_eligible'])
        self.assertEqual(self.client.post(self.url + '?target=hotel', {'rating': 5, 'comment': 'Great hotel'}, format='json').status_code, 201)
        self.assertEqual(self.client.post(self.url + '?target=room', {'rating': 2, 'comment': 'Noisy room'}, format='json').status_code, 201)
        self.assertEqual(self.client.post(self.url + '?target=room', {'rating': 3, 'comment': 'Again'}, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.url + '?target=vehicle', {'rating': 1, 'comment': 'Wrong'}, format='json').status_code, 400)
        self.assertEqual(self.client.get(self.url + '?target=room').data['review']['comment'], 'Noisy room')
        self.assertEqual(self.client.get(self.url + '?target=hotel').data['review']['comment'], 'Great hotel')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'CONFIRMED')
        self.client.logout()
        hotel = self.client.get(f'/api/browse/hotels/{self.hotel.pk}/').data
        room = next(item for item in hotel['rooms'] if item['id'] == self.room.pk)
        self.assertEqual((hotel['average_rating'], hotel['review_count']), (5.0, 1))
        self.assertEqual((room['average_rating'], room['review_count']), (2.0, 1))
        self.assertEqual(self.client.get(f'/api/reviews/rooms/{self.room.pk}/').data['results'][0]['comment'], 'Noisy room')
        self.assertEqual(self.client.get(f'/api/reviews/hotels/{self.hotel.pk}/').data['results'][0]['comment'], 'Great hotel')
        self.other_room = Room.objects.get(hotel=self.hotel, name='Deluxe')
        self.assertEqual(self.client.get(f'/api/reviews/rooms/{self.other_room.pk}/').data['count'], 0)

    def test_end_time_payment_refund_and_ownership_control_review_access(self):
        self.client.force_login(self.customer)
        self.booking.end_at = timezone.now() + timedelta(hours=1)
        self.booking.save(update_fields=['end_at'])
        self.assertFalse(self.client.get(f'/api/bookings/{self.booking.pk}/').data['review_eligible'])
        self.assertEqual(self.client.post(self.url + '?target=room', {'rating': 4, 'comment': 'Too early'}, format='json').status_code, 409)
        self.booking.end_at = timezone.now() - timedelta(hours=1)
        self.booking.save(update_fields=['end_at'])
        DemoRefund.objects.create(payment=self.payment, amount='95', fee='5')
        self.assertFalse(self.client.get(f'/api/bookings/{self.booking.pk}/').data['review_eligible'])
        self.assertEqual(self.client.post(self.url, {'rating': 4, 'comment': 'Refunded'}, format='json').status_code, 409)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.url + '?target=room').status_code, 404)
        self.assertEqual(self.client.post(self.url + '?target=room', {'rating': 4, 'comment': 'Not mine'}, format='json').status_code, 404)
        self.assertFalse(Review.objects.exists())

    def test_ended_confirmed_vehicle_can_be_reviewed_and_target_is_restricted(self):
        now = timezone.now()
        vehicle_booking = Booking.objects.create(customer=self.customer, vehicle=self.vehicle, road_type='road', start_at=now - timedelta(days=2), end_at=now - timedelta(days=1), expires_at=now - timedelta(days=2), unit_price='100', total_price='100', status='CONFIRMED')
        DemoPayment.objects.create(booking=vehicle_booking, amount='100')
        self.client.force_login(self.customer)
        url = f'/api/reviews/bookings/{vehicle_booking.pk}/'
        self.assertEqual(self.client.post(url + '?target=room', {'rating': 5, 'comment': 'Wrong'}, format='json').status_code, 400)
        self.assertEqual(self.client.post(url + '?target=vehicle', {'rating': 4, 'comment': 'Good vehicle'}, format='json').status_code, 201)
        self.client.logout()
        self.assertEqual(self.client.get(f'/api/browse/vehicles/{self.vehicle.pk}/').data['review_count'], 1)
        self.assertEqual(self.client.get(f'/api/reviews/vehicles/{self.vehicle.pk}/').data['results'][0]['comment'], 'Good vehicle')

    def test_migration_classifies_legacy_vehicle_reviews_without_changing_hotel_reviews(self):
        now = timezone.now()
        vehicle_booking = Booking.objects.create(customer=self.customer, vehicle=self.vehicle, road_type='road', start_at=now - timedelta(days=2), end_at=now - timedelta(days=1), expires_at=now - timedelta(days=2), unit_price='100', total_price='100', status='CONFIRMED')
        hotel_review = Review.objects.create(booking=self.booking, target='hotel', rating=4, comment='Hotel')
        vehicle_review = Review.objects.create(booking=vehicle_booking, target='hotel', rating=3, comment='Vehicle')
        migration = import_module('reviews.migrations.0002_review_target_alter_review_booking_and_more')
        migration.classify_existing_reviews(apps, SimpleNamespace(connection=SimpleNamespace(alias='default')))
        hotel_review.refresh_from_db()
        vehicle_review.refresh_from_db()
        self.assertEqual((hotel_review.target, vehicle_review.target), ('hotel', 'vehicle'))
