from datetime import timedelta, timezone as datetime_timezone
from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.db import OperationalError, transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, ValidationError

from accounts.models import User
from hotels.models import Room
from vehicles.models import Vehicle
from .models import Booking
from .policy import CANCELLATION_FEE_RATE, POLICY_VERSION
from payments.calculations import refund_amounts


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


def billable_days(start_at, end_at):
    return (end_at - start_at + timedelta(days=1) - timedelta(microseconds=1)) // timedelta(days=1)


def validate_listing(resource, kind, start_at, end_at, guests, now):
    owner = resource.hotel.owner if kind == "room" else resource.owner
    role = User.Role.HOTEL_OWNER if kind == "room" else User.Role.VEHICLE_OWNER
    if not resource.is_available or not owner.is_active or owner.role != role:
        raise Conflict()
    if start_at <= now:
        raise ValidationError({"start": "Start must be in the future."})
    if end_at <= start_at or end_at - start_at > timedelta(days=365):
        raise ValidationError({"end": "End must be after start and within 365 days."})
    if kind == "room" and (guests is None or guests < 1 or guests > resource.capacity):
        raise ValidationError({"guests": "Guest count must be within the room capacity."})


def quote_details(customer, resource, kind, start_at, end_at, guests, road_type):
    rate = resource.price_per_night if kind == "room" else (resource.off_road_price_per_day if road_type == Booking.RoadType.OFF_ROAD else resource.road_price_per_day)
    total = rate * billable_days(start_at, end_at)
    owner = resource.hotel.owner if kind == "room" else resource.owner
    return {"customer": customer.pk, "kind": kind, "resource_id": resource.pk,
            "owner_id": owner.pk, "owner_name": owner.username, "name": resource.name,
            "hotel_name": resource.hotel.name if kind == "room" else None,
            "location": resource.hotel.location if kind == "room" else resource.location,
            "capacity": resource.capacity if kind == "room" else resource.seating_capacity,
            "start": start_at.astimezone(datetime_timezone.utc).isoformat(),
            "end": end_at.astimezone(datetime_timezone.utc).isoformat(),
            "guests": guests if kind == "room" else None, "road_type": road_type,
            "unit_price": str(rate), "total_price": str(total), "terms_version": POLICY_VERSION,
            "hold_minutes": settings.BOOKING_HOLD_MINUTES, "cancellation_fee_rate": str(CANCELLATION_FEE_RATE)}


def preview(*, customer, kind, resource_id, start_at, end_at, guests=None, road_type=""):
    model = Room if kind == "room" else Vehicle
    try:
        resource = model.objects.select_related("hotel__owner" if kind == "room" else "owner").filter(pk=resource_id).first()
        if resource is None:
            raise NotFound("Listing not found.")
        now = timezone.now()
        validate_listing(resource, kind, start_at, end_at, guests, now)
        active = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.RESERVED, expires_at__gt=now)
        if Booking.objects.filter(active, **{kind: resource}, start_at__lt=end_at, end_at__gt=start_at).exists():
            raise Conflict()
        data = quote_details(customer, resource, kind, start_at, end_at, guests, road_type)
        fee, refund = refund_amounts(Decimal(data["total_price"]))
        owner = resource.hotel.owner if kind == "room" else resource.owner
        return {"resource_name": f"{resource.hotel.name}: {resource.name}" if kind == "room" else resource.name,
                "location": resource.hotel.location if kind == "room" else resource.location,
                "owner_name": owner.username, "capacity": resource.capacity if kind == "room" else resource.seating_capacity,
                "start_at": start_at, "end_at": end_at, "guests": data["guests"], "road_type": road_type,
                "billing_units": billable_days(start_at, end_at), "unit_price": data["unit_price"], "total_price": data["total_price"],
                "cancellation_fee": str(fee), "expected_refund": str(refund), "hold_minutes": settings.BOOKING_HOLD_MINUTES,
                "terms_version": POLICY_VERSION, "quote_token": signing.dumps(data, salt="booking-preview-v1"),
                "notice": "Availability and price are rechecked when you reserve; this preview does not hold the listing."}
    except OperationalError as exc:
        if "locked" in str(exc).lower() or "busy" in str(exc).lower():
            raise Busy() from exc
        raise


def reserve(*, customer, kind, resource_id, start_at, end_at, terms_accepted, terms_version, road_type="", guests=None, quote_token=None):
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
            now = timezone.now()
            validate_listing(resource, kind, start_at, end_at, guests, now)
            data = quote_details(customer, resource, kind, start_at, end_at, guests, road_type)
            if quote_token:
                try:
                    quoted = signing.loads(quote_token, salt="booking-preview-v1", max_age=900)
                except signing.BadSignature as exc:
                    raise Conflict("The price preview has expired or is invalid. Review the booking again.") from exc
                if quoted != data:
                    raise Conflict("The listing or price has changed. Review the booking again.")
            resource_filter = {kind: resource}
            Booking.objects.filter(**resource_filter, status=Booking.Status.RESERVED, expires_at__lte=now).update(status=Booking.Status.EXPIRED)
            active = Q(status=Booking.Status.CONFIRMED) | Q(status=Booking.Status.RESERVED, expires_at__gt=now)
            if Booking.objects.filter(active, **resource_filter, start_at__lt=end_at, end_at__gt=start_at).exists():
                raise Conflict()
            days = billable_days(start_at, end_at)
            rate = resource.price_per_night if kind == "room" else (resource.off_road_price_per_day if road_type == Booking.RoadType.OFF_ROAD else resource.road_price_per_day)
            return Booking.objects.create(customer=customer, **resource_filter, road_type=road_type, start_at=start_at, end_at=end_at, expires_at=min(now + timedelta(minutes=settings.BOOKING_HOLD_MINUTES), start_at), unit_price=rate, total_price=rate * days, terms_version=POLICY_VERSION, terms_accepted_at=now, guests=guests if kind == "room" else None)
    except OperationalError as exc:
        if "locked" in str(exc).lower() or "busy" in str(exc).lower():
            raise Busy() from exc
        raise
