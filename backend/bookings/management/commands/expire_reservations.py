from django.core.management.base import BaseCommand
from bookings.services import expire_reservations


class Command(BaseCommand):
    help = "Mark elapsed unpaid reservation holds as expired."

    def handle(self, *args, **options):
        self.stdout.write(f"Expired {expire_reservations()} reservation(s).")
