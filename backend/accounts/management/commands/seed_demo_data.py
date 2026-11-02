"""Add fictional local demo listings without modifying existing records."""
import os
import secrets
import stat
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import User
from config.images import SafeImageField
from hotels.models import Hotel, Room
from vehicles.models import Vehicle

ACCOUNTS = {
    'demo_hotel_owner_1': User.Role.HOTEL_OWNER,
    'demo_hotel_owner_2': User.Role.HOTEL_OWNER,
    'demo_vehicle_owner_1': User.Role.VEHICLE_OWNER,
    'demo_vehicle_owner_2': User.Role.VEHICLE_OWNER,
    'demo_customer': User.Role.CUSTOMER,
}
HOTELS = [
    ('Kathmandu Thamel Heights (Demo)', 'Thamel, Kathmandu', 'demo_hotel_owner_1', "A comfortable city hotel close to Kathmandu's popular tourist district."),
    ('Boudha Garden Hotel (Demo)', 'Boudha, Kathmandu', 'demo_hotel_owner_1', 'A peaceful hotel offering comfortable accommodation near Boudhanath.'),
    ('Lazimpat City Suites (Demo)', 'Lazimpat, Kathmandu', 'demo_hotel_owner_2', 'A modern hotel suitable for visitors and business travelers.'),
    ('Kathmandu Durbar Heritage Inn (Demo)', 'Basantapur, Kathmandu', 'demo_hotel_owner_2', 'A heritage-inspired accommodation option near Kathmandu Durbar Square.'),
]
VEHICLES = [
    ('Mahindra Scorpio SUV (Demo)', 'demo_vehicle_owner_1', 7, '5000.00', '8000.00', 'good'),
    ('Mahindra Bolero 4WD (Demo)', 'demo_vehicle_owner_1', 7, '4500.00', '7000.00', 'good'),
    ('Toyota Hilux 4x4 (Demo)', 'demo_vehicle_owner_2', 5, '7000.00', '10000.00', 'excellent'),
    ('Suzuki Jimny 4WD (Demo)', 'demo_vehicle_owner_2', 4, '4000.00', '6000.00', 'excellent'),
]
IMAGE_NOTICE = 'Fictional demo listing. The image is AI-generated and illustrative, not a photograph of this listing.'
ASSETS = Path(__file__).resolve().parents[2] / 'demo_assets'


def credentials_path():
    return Path(settings.BASE_DIR).parent / '.local' / 'demo_credentials.txt'


def write_credentials(path, entries):
    """Never replace existing credentials or follow a credentials-file symlink."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.parent.is_symlink() or stat.S_IMODE(path.parent.stat().st_mode) & 0o077:
        raise CommandError('Credential directory must be private (mode 700) and not a symlink.')
    flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) & 0o077:
            raise CommandError('Credential file must be a private regular file (mode 600).')
        with os.fdopen(fd, 'a', encoding='utf-8') as handle:
            fd = -1
            for username, password in entries:
                handle.write(f'{username}: {password}\n')
    finally:
        if fd != -1:
            os.close(fd)


class Command(BaseCommand):
    help = 'Safely create fictional demo users and listings without overwriting records.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', help='Validate and report without saving records or credentials.')

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        counts = {'users': 0, 'hotels': 0, 'rooms': 0, 'vehicles': 0}
        credentials = []
        created_files = []
        images = {}

        def image_for(kind, field):
            if dry_run:
                return ''
            if kind not in images:
                path = ASSETS / f'{kind}.jpg'
                data = path.read_bytes()
                clean = SafeImageField().run_validation(SimpleUploadedFile(path.name, data, content_type='image/jpeg'))
                saved = field.storage.save(f'demo/{kind}-{clean.name}', clean)
                created_files.append((field.storage, saved))
                images[kind] = saved
            return images[kind]

        try:
            with transaction.atomic():
                owners = {}
                for username, role in ACCOUNTS.items():
                    user = User.objects.filter(username=username).first()
                    if user:
                        if user.role != role or not user.is_active or user.is_staff or user.is_superuser:
                            raise CommandError(f'Existing account {username} is not an eligible demo {role}; no changes made.')
                    else:
                        password = secrets.token_urlsafe(24)
                        user = User(username=username, role=role, is_active=True, is_staff=False, is_superuser=False)
                        user.set_password(password)
                        user.full_clean()
                        user.save()
                        credentials.append((username, password))
                        counts['users'] += 1
                    owners[username] = user

                for name, location, owner_name, description in HOTELS:
                    matches = list(Hotel.objects.filter(name=name)[:2])
                    if len(matches) > 1 or (matches and matches[0].owner_id != owners[owner_name].pk):
                        raise CommandError(f'Conflicting hotel name: {name}; no changes made.')
                    if matches:
                        hotel = matches[0]
                    else:
                        hotel = Hotel(name=name, location=location, owner=owners[owner_name], description=f'{description} {IMAGE_NOTICE}')
                        hotel.image = image_for('hotel', hotel._meta.get_field('image'))
                        hotel.full_clean(); hotel.save(); counts['hotels'] += 1
                    for room_name, capacity, price in [('Standard Room', 2, '3000.00'), ('Deluxe Room', 3, '5000.00')]:
                        if not Room.objects.filter(hotel=hotel, name=room_name).exists():
                            room = Room(hotel=hotel, name=room_name, capacity=capacity, price_per_night=price, is_available=True, description=IMAGE_NOTICE)
                            room.image = image_for('room', room._meta.get_field('image'))
                            room.full_clean(); room.save(); counts['rooms'] += 1

                for name, owner_name, seats, road, off_road, condition in VEHICLES:
                    matches = list(Vehicle.objects.filter(name=name)[:2])
                    if len(matches) > 1 or (matches and matches[0].owner_id != owners[owner_name].pk):
                        raise CommandError(f'Conflicting vehicle name: {name}; no changes made.')
                    if not matches:
                        vehicle = Vehicle(name=name, owner=owners[owner_name], location='Kathmandu', description=IMAGE_NOTICE,
                                          condition=condition, seating_capacity=seats, road_price_per_day=road,
                                          off_road_price_per_day=off_road, is_available=True)
                        vehicle.image = image_for('vehicle', vehicle._meta.get_field('image'))
                        vehicle.full_clean(); vehicle.save(); counts['vehicles'] += 1
                if dry_run:
                    transaction.set_rollback(True)
                elif credentials:
                    write_credentials(credentials_path(), credentials)
        except Exception:
            for storage, name in created_files:
                storage.delete(name)
            raise
        action = 'Would create' if dry_run else 'Created'
        self.stdout.write(f"{action}: " + ', '.join(f'{number} {kind}' for kind, number in counts.items()))
        self.stdout.write('Existing matching records and passwords were preserved.')
        if credentials and not dry_run:
            self.stdout.write(f'New credentials saved privately to {credentials_path()}.')
