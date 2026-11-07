from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from bookings.models import Booking
from hotels.models import Hotel, Room
from payments.models import DemoPayment, DemoRefund
from vehicles.models import Vehicle


class FinancialReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.customer = User.objects.create_user('customer')
        cls.hotel_owner = User.objects.create_user('hotel_owner', role=User.Role.HOTEL_OWNER)
        cls.other_owner = User.objects.create_user('other_owner', role=User.Role.HOTEL_OWNER)
        cls.vehicle_owner = User.objects.create_user('vehicle_owner', role=User.Role.VEHICLE_OWNER)
        cls.empty_owner = User.objects.create_user('empty_owner', role=User.Role.VEHICLE_OWNER)
        cls.staff = User.objects.create_user('staff', is_staff=True)
        cls.admin = User.objects.create_superuser('admin', password='test-password')
        cls.hotel = Hotel.objects.create(name='Hotel', owner=cls.hotel_owner, location='Here')
        room = Room.objects.create(hotel=cls.hotel, name='Room', capacity=2, price_per_night='3500')
        other_hotel = Hotel.objects.create(name='Other', owner=cls.other_owner, location='Here')
        other_room = Room.objects.create(hotel=other_hotel, name='Room', capacity=2, price_per_night='200')
        vehicle = Vehicle.objects.create(name='Jeep', owner=cls.vehicle_owner, location='Here', condition='good', seating_capacity=4, road_price_per_day='100', off_road_price_per_day='150')
        now = timezone.now()
        base = {'customer': cls.customer, 'start_at': now + timedelta(days=2), 'end_at': now + timedelta(days=3), 'expires_at': now + timedelta(minutes=10), 'unit_price': '100', 'total_price': '100'}
        hotel_booking = Booking.objects.create(room=room, status='CANCELLED', **base)
        vehicle_booking = Booking.objects.create(vehicle=vehicle, road_type='road', status='CANCELLED', **base)
        other_booking = Booking.objects.create(room=other_room, status='CONFIRMED', **{**base, 'start_at': now + timedelta(days=4), 'end_at': now + timedelta(days=5)})
        Booking.objects.create(room=room, status='RESERVED', **{**base, 'expires_at': now - timedelta(seconds=1)})
        payment = DemoPayment.objects.create(booking=hotel_booking, amount='3500.00')
        DemoRefund.objects.create(payment=payment, amount='3325.00', fee='175.00')
        payment = DemoPayment.objects.create(booking=vehicle_booking, amount='100.05')
        DemoRefund.objects.create(payment=payment, amount='95.05', fee='5.00')
        DemoPayment.objects.create(booking=other_booking, amount='200.00')
        cls.first_date = timezone.localtime(base['start_at']).date().isoformat()

    def setUp(self):
        self.client = APIClient()

    def test_role_scoping_and_exact_recorded_totals(self):
        for user, gross, refunds, fees, net, total in [(self.hotel_owner, '3500.00', '3325.00', '175.00', '175.00', 2), (self.vehicle_owner, '100.05', '95.05', '5.00', '5.00', 1), (self.other_owner, '200.00', '0.00', '0.00', '200.00', 1), (self.empty_owner, '0.00', '0.00', '0.00', '0.00', 0), (self.admin, '3800.05', '3420.05', '180.00', '380.00', 4)]:
            self.client.force_login(user)
            data = self.client.get('/api/bookings/report/').data
            self.assertEqual((data['demo']['gross_payments'], data['demo']['refunds'], data['demo']['cancellation_fees'], data['demo']['net_collections'], data['bookings']['total']), (gross, refunds, fees, net, total))
        self.client.force_login(self.admin)
        data = self.client.get('/api/bookings/report/').data
        self.assertEqual((data['demo']['payment_count'], data['demo']['refund_count']), (3, 2))
        self.assertEqual((data['bookings']['hotels'], data['bookings']['vehicles'], data['bookings']['expired']), (3, 1, 1))

    def test_only_vendor_and_superuser_can_access(self):
        self.assertIn(self.client.get('/api/bookings/report/').status_code, (401, 403))
        for user in (self.customer, self.staff):
            self.client.force_login(user)
            self.assertEqual(self.client.get('/api/bookings/report/').status_code, 403)

    def test_date_filters_validate_and_select_booking_start(self):
        self.client.force_login(self.admin)
        data = self.client.get('/api/bookings/report/', {'date_from': self.first_date, 'date_to': self.first_date}).data
        self.assertEqual((data['bookings']['total'], data['demo']['gross_payments']), (3, '3600.05'))
        for params in ({'date_from': 'bad'}, {'date_from': '2027-02-02', 'date_to': '2027-02-01'}, {'type': 'hotel'}, {'date_to': '9999-12-31'}):
            self.assertEqual(self.client.get('/api/bookings/report/', params).status_code, 400)
        self.assertEqual(self.client.get('/api/bookings/report/?date_from=2027-01-01&date_from=2027-01-02').status_code, 400)

    def test_reassignment_follows_current_owner_and_does_not_change_records(self):
        self.hotel.owner = self.other_owner
        self.hotel.save(update_fields=['owner'])
        self.client.force_login(self.hotel_owner)
        self.assertEqual(self.client.get('/api/bookings/report/').data['demo']['gross_payments'], '0.00')
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.get('/api/bookings/report/').data['demo']['gross_payments'], '3700.00')
        self.assertEqual(DemoPayment.objects.count(), 3)
        self.assertEqual(DemoRefund.objects.count(), 2)
        self.assertEqual(DemoRefund.objects.get(payment__booking__room__hotel=self.hotel).fee, Decimal('175.00'))

    def test_historical_full_refund_is_reported_as_recorded(self):
        payment = DemoPayment.objects.get(booking__room__hotel__owner=self.other_owner)
        DemoRefund.objects.create(payment=payment, amount='200.00', fee='0.00')
        self.client.force_login(self.admin)
        demo = self.client.get('/api/bookings/report/').data['demo']
        self.assertEqual((demo['refunds'], demo['cancellation_fees'], demo['net_collections']), ('3620.05', '180.00', '180.00'))
