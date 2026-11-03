from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Booking(models.Model):
    class Status(models.TextChoices):
        RESERVED = "RESERVED", "Reserved"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"
        EXPIRED = "EXPIRED", "Expired"

    class RoadType(models.TextChoices):
        ROAD = "road", "Road"
        OFF_ROAD = "off_road", "Off-road"

    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings")
    room = models.ForeignKey("hotels.Room", on_delete=models.PROTECT, null=True, blank=True, related_name="bookings")
    vehicle = models.ForeignKey("vehicles.Vehicle", on_delete=models.PROTECT, null=True, blank=True, related_name="bookings")
    road_type = models.CharField(max_length=10, choices=RoadType.choices, blank=True, default="")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.RESERVED)
    guests = models.PositiveSmallIntegerField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='completed_bookings', null=True, blank=True)
    terms_version = models.CharField(max_length=32, null=True, blank=True)
    terms_accepted_at = models.DateTimeField(null=True, blank=True)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    total_price = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(Q(room__isnull=False, vehicle__isnull=True, road_type="") | Q(room__isnull=True, vehicle__isnull=False, road_type__in=["road", "off_road"])), name="booking_one_resource_and_road_type"),
            models.CheckConstraint(condition=(Q(terms_version__isnull=True, terms_accepted_at__isnull=True) | (Q(terms_version__isnull=False, terms_accepted_at__isnull=False) & ~Q(terms_version=""))), name="booking_terms_pair"),
            models.CheckConstraint(condition=(Q(guests__isnull=True) | Q(room__isnull=False, guests__gte=1)), name="booking_valid_guests"),
            models.CheckConstraint(condition=Q(end_at__gt=F("start_at")), name="booking_end_after_start"),
            models.CheckConstraint(condition=Q(unit_price__gt=0, total_price__gt=0), name="booking_prices_positive"),
            models.CheckConstraint(condition=Q(status__in=["RESERVED", "CONFIRMED", "CANCELLED", "COMPLETED", "EXPIRED"]), name="booking_valid_status"),
        ]
        indexes = [models.Index(fields=["room", "start_at", "end_at"]), models.Index(fields=["vehicle", "start_at", "end_at"])]
