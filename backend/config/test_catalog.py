from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import User
from hotels.models import Hotel, Room
from vehicles.models import Vehicle


class CatalogTests(TestCase):
    def setUp(self):
        users = get_user_model().objects
        self.hotel_owner = users.create_user('hotel-owner', role=User.Role.HOTEL_OWNER, email='private@example.com')
        self.vehicle_owner = users.create_user('driver', role=User.Role.VEHICLE_OWNER, email='private@example.com')
        self.hotel = Hotel.objects.create(name='Mountain', location='Pokhara', owner=self.hotel_owner)
        self.other_hotel = Hotel.objects.create(name='City', location='Kathmandu', owner=self.hotel_owner)
        Room.objects.create(hotel=self.hotel, name='Small', capacity=1, price_per_night='50.00')
        Room.objects.create(hotel=self.hotel, name='Large', capacity=4, price_per_night='200.00')
        Room.objects.create(hotel=self.hotel, name='Hidden', capacity=10, price_per_night='10.00', is_available=False)
        self.vehicle = Vehicle.objects.create(owner=self.vehicle_owner, name='Jeep', location='Pokhara', condition='good', seating_capacity=5, road_price_per_day='100.00', off_road_price_per_day='150.00')
        self.hidden = Vehicle.objects.create(owner=self.vehicle_owner, name='Unavailable', location='Pokhara', condition='fair', seating_capacity=8, road_price_per_day='50.00', off_road_price_per_day='60.00', is_available=False)

    def test_public_hotels_filter_on_same_available_room(self):
        response = self.client.get('/api/browse/hotels/', {'location': 'pOkH', 'guests': 4, 'max_price': '200.00'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([x['id'] for x in response.json()['results']], [self.hotel.id])
        self.assertEqual(response.json()['results'][0]['min_price'], '50.00')
        response = self.client.get('/api/browse/hotels/', {'guests': 4, 'max_price': '60.00'})
        self.assertEqual(response.json()['results'], [])
        self.assertEqual(self.client.get('/api/browse/hotels/', {'guests': 8}).json()['results'], [])

    def test_public_hotel_detail_only_has_available_rooms_and_no_owner_data(self):
        response = self.client.get(f'/api/browse/hotels/{self.hotel.id}/')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual({room['name'] for room in data['rooms']}, {'Small', 'Large'})
        self.assertNotIn('owner', data)
        self.assertNotIn('email', str(data))
        self.assertIsNone(self.client.get(f'/api/browse/hotels/{self.other_hotel.id}/').json()['min_price'])

    def test_public_vehicles_filter_and_detail_exclude_unavailable(self):
        response = self.client.get('/api/browse/vehicles/', {'location': 'POKH', 'seats': 5, 'max_price': '100', 'condition': 'good'})
        self.assertEqual([x['id'] for x in response.json()['results']], [self.vehicle.id])
        data = self.client.get(f'/api/browse/vehicles/{self.vehicle.id}/').json()
        self.assertEqual(data['owner_name'], 'driver')
        self.assertNotIn('owner', data)
        self.assertNotIn('email', str(data))
        self.assertEqual(self.client.get(f'/api/browse/vehicles/{self.hidden.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/browse/vehicles/', {'seats': 6}).json()['results'], [])
        self.assertEqual(self.client.get('/api/browse/vehicles/', {'max_price': '99.99'}).json()['results'], [])

    def test_invalid_filters_and_read_only_methods(self):
        for url, params in [('/api/browse/hotels/', {'guests': 0}), ('/api/browse/hotels/', {'max_price': 'nan'}), ('/api/browse/vehicles/', {'seats': -1}), ('/api/browse/vehicles/', {'condition': 'broken'}), ('/api/browse/vehicles/', {'max_price': '1.001'})]:
            self.assertEqual(self.client.get(url, params).status_code, 400)
        for url in ('/api/browse/hotels/', f'/api/browse/hotels/{self.hotel.id}/', '/api/browse/vehicles/', f'/api/browse/vehicles/{self.vehicle.id}/'):
            self.assertEqual(self.client.post(url, {}).status_code, 405)

    def test_deactivated_or_wrong_role_owners_are_hidden(self):
        self.hotel_owner.is_active = False
        self.hotel_owner.save()
        self.vehicle_owner.role = User.Role.CUSTOMER
        self.vehicle_owner.save()
        self.assertEqual(self.client.get('/api/browse/hotels/').json()['results'], [])
        self.assertEqual(self.client.get(f'/api/browse/hotels/{self.hotel.id}/').status_code, 404)
        self.assertEqual(self.client.get('/api/browse/vehicles/').json()['results'], [])
        self.assertEqual(self.client.get(f'/api/browse/vehicles/{self.vehicle.id}/').status_code, 404)

    def test_pagination(self):
        for i in range(13):
            Hotel.objects.create(name=f'Hotel {i}', location='Here', owner=self.hotel_owner)
        first = self.client.get('/api/browse/hotels/').json()
        second = self.client.get('/api/browse/hotels/', {'page': 2}).json()
        self.assertEqual(first['count'], 15)
        self.assertEqual(len(first['results']), 12)
        self.assertEqual(len(second['results']), 3)
        self.assertIsNone(second['next'])
