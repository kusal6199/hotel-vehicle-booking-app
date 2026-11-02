from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings

from accounts.models import User
from hotels.models import Hotel, Room
from vehicles.models import Vehicle
from .management.commands.seed_demo_data import ACCOUNTS, HOTELS, VEHICLES


class DemoSeedTests(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.settings = override_settings(MEDIA_ROOT=Path(self.temp.name) / 'media')
        self.settings.enable()
        self.addCleanup(self.settings.disable)
        self.credentials = Path(self.temp.name) / 'private' / 'credentials.txt'
        self.credentials.parent.mkdir(mode=0o700)
        self.patch = patch('accounts.management.commands.seed_demo_data.credentials_path', return_value=self.credentials)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def seed(self, *args):
        output = StringIO()
        call_command('seed_demo_data', *args, stdout=output)
        return output.getvalue()

    def test_idempotent_seed_and_permissions(self):
        existing = User.objects.create_user('existing', password='unchanged-password')
        self.seed()
        before = self.credentials.read_bytes()
        self.assertEqual(self.credentials.stat().st_mode & 0o777, 0o600)
        self.assertEqual((User.objects.count(), Hotel.objects.count(), Room.objects.count(), Vehicle.objects.count()), (6, 4, 8, 4))
        self.seed()
        self.assertEqual(before, self.credentials.read_bytes())
        self.assertTrue(User.objects.get(pk=existing.pk).check_password('unchanged-password'))
        self.assertEqual((User.objects.count(), Hotel.objects.count(), Room.objects.count(), Vehicle.objects.count()), (6, 4, 8, 4))
        for username, role in ACCOUNTS.items():
            user = User.objects.get(username=username)
            self.assertEqual(user.role, role)
            self.assertTrue(user.is_active and not user.is_staff and not user.is_superuser)
        client = Client(enforce_csrf_checks=True)
        hotels = client.get('/api/browse/hotels/').json()['results']
        vehicles = client.get('/api/browse/vehicles/').json()['results']
        self.assertEqual({item['name'] for item in hotels}, {item[0] for item in HOTELS})
        self.assertEqual({item['name'] for item in vehicles}, {item[0] for item in VEHICLES})
        self.assertTrue(all(h.rooms.filter(is_available=True).count() == 2 for h in Hotel.objects.all()))
        self.assertTrue(all(v.off_road_price_per_day > v.road_price_per_day for v in Vehicle.objects.all()))
        self.assertTrue(all(h.image for h in Hotel.objects.all()))
        client.force_login(User.objects.get(username='demo_hotel_owner_2'))
        other_hotel = Hotel.objects.get(name=HOTELS[0][0])
        self.assertNotEqual(client.get(f'/api/hotels/{other_hotel.pk}/').status_code, 200)
        client.force_login(User.objects.get(username='demo_vehicle_owner_2'))
        other_vehicle = Vehicle.objects.get(name=VEHICLES[0][0])
        self.assertNotEqual(client.get(f'/api/vehicles/{other_vehicle.pk}/').status_code, 200)
        client.force_login(User.objects.get(username='demo_customer'))
        self.assertEqual(client.get('/api/hotels/').status_code, 403)
        self.assertEqual(client.get('/api/vehicles/').status_code, 403)

    def test_dry_run_does_not_write_database_or_credentials(self):
        self.seed('--dry-run')
        self.assertFalse(User.objects.exists())
        self.assertFalse(self.credentials.exists())
        self.assertFalse(Hotel.objects.exists())

    def test_conflicting_existing_account_is_not_modified(self):
        user = User.objects.create_superuser('demo_hotel_owner_1', password='unchanged-password')
        with self.assertRaises(CommandError):
            self.seed()
        user.refresh_from_db()
        self.assertTrue(user.is_superuser and user.check_password('unchanged-password'))
        self.assertFalse(Hotel.objects.exists())
        self.assertFalse(self.credentials.exists())

    def test_conflicting_listing_rolls_back_new_accounts(self):
        owner = User.objects.create_user('another_owner', password='unchanged-password', role=User.Role.HOTEL_OWNER)
        hotel = Hotel.objects.create(name=HOTELS[0][0], location='Existing', owner=owner)
        with self.assertRaises(CommandError):
            self.seed()
        self.assertEqual(User.objects.count(), 1)
        hotel.refresh_from_db()
        self.assertEqual((hotel.owner_id, hotel.location), (owner.pk, 'Existing'))
        self.assertFalse(self.credentials.exists())
