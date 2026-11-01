from datetime import timedelta

from django.conf import settings
from django.db import OperationalError, transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, ValidationError

from accounts.models import User
from hotels.models import Room
from vehicles.models import Vehicle
from .models import Booking
from .policy import POLICY_VERSION


class Conflict(APIException):
    status_code = 409
    default_detail = "This listing is not available for the selected dates."


class Busy(APIException):
    status_code = 503
    default_detail = "The database is busy. Please retry your reservation."


class ProtectedListing(APIException):
    status_code = 409
    default_detail = "This listing has booking history and cannot be deleted."


def expire_reservations(now=None):
    return Booking.objects.filter(status=Booking.Status.RESERVED, expires_at__lte=now or timezone.now()).update(status=Booking.Status.EXPIRED)


def reserve(*, customer, kind, resource_id, start_at, end_at, terms_accepted, terms_version, road_type=""):
    """Acquire SQLite's write lock before reading availability and inserting."""
    if terms_accepted is not True or terms_version != POLICY_VERSION:
        raise ValidationError({"terms": "Review and accept the current booking terms."})
    model = Room if kind == "room" else Vehicle
    try:
        with transaction.atomic():
            # An UPDATE is deliberately the first database statement in this transaction.
            if not model.objects.filter(pk=resource_id).update(is_available=F("is_available")):
                raise NotFound("Listing not found.")
            resource = model.objects.select_related("hotel__owner" if kind == "room" else "owner").get(pk=resource_id)
            owner = resource.hotel.owner if kind == "room" else resource.owner
            expected_role = User.Role.HOTEL_OWNER if kind == "room" else User.Role.VEHICLE_OWNER
            if not resource.is_available or not owner.is_active or owner.role != expected_role:
                raise Conflict()
            now = timezone.now()
            if start_at <= now:
                raise ValidationError({"start": "Start must be in the future."})
            if end_at <= start_at or end_at - start_at > timedelta(days=365):
                raise ValidationError({"end": "End must be after start and within 365 days."})
            resource_filter = {kind: resource}
            Booking.objects.filter(**resource_filter, status=Booking.Status.RESERVED, expires_at__lte=now).update(status=Booking.Status.EXPIRED)
            active = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.RESERVED, expires_at__gt=now)
            if Booking.objects.filter(active, **resource_filter, start_at__lt=end_at, end_at__gt=start_at).exists():
                raise Conflict()
            days = (end_at - start_at + timedelta(days=1) - timedelta(microseconds=1)) // timedelta(days=1)
            rate = resource.price_per_night if kind == "room" else (resource.off_road_price_per_day if road_type == Booking.RoadType.OFF_ROAD else resource.road_price_per_day)
            return Booking.objects.create(customer=customer, **resource_filter, road_type=road_type, start_at=start_at, end_at=end_at, expires_at=min(now + timedelta(minutes=settings.BOOKING_HOLD_MINUTES), start_at), unit_price=rate, total_price=rate * days, terms_version=POLICY_VERSION, terms_accepted_at=now)
    except OperationalError as exc:
        if "locked" in str(exc).lower() or "busy" in str(exc).lower():
            raise Busy() from exc
        raise
