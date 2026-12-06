from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from payments.serializers import PaymentSerializer
from payments.calculations import refund_amounts
from .models import Booking
from .policy import POLICY_VERSION


class ConsentSerializer(serializers.Serializer):
    terms_accepted = serializers.BooleanField()
    terms_version = serializers.CharField(max_length=32)
    quote_token = serializers.CharField(required=False, max_length=4096)

    def validate(self, attrs):
        if self.initial_data.get("terms_accepted") is not True:
            raise serializers.ValidationError({"terms_accepted": "You must accept the booking terms."})
        if attrs["terms_version"] != POLICY_VERSION:
            raise serializers.ValidationError({"terms_version": "Terms have changed. Reload and review the current terms."})
        return attrs


class HotelPreviewRequest(serializers.Serializer):
    room_id = serializers.IntegerField(min_value=1)
    check_in = serializers.DateField()
    check_out = serializers.DateField()
    guests = serializers.IntegerField(min_value=1, max_value=32767, default=1)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        tz = ZoneInfo("Asia/Kathmandu")
        attrs["start_at"] = datetime.combine(attrs["check_in"], time(14), tzinfo=tz)
        attrs["end_at"] = datetime.combine(attrs["check_out"], time(14), tzinfo=tz)
        return attrs


class HotelRequest(HotelPreviewRequest, ConsentSerializer):
    pass


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else None
        except ValueError:
            parsed = None
        if parsed is None or timezone.is_naive(parsed):
            raise serializers.ValidationError("Provide an ISO 8601 date and time with a UTC offset.")
        return super().to_internal_value(value)


class VehiclePreviewRequest(serializers.Serializer):
    vehicle_id = serializers.IntegerField(min_value=1)
    start_at = AwareDateTimeField()
    end_at = AwareDateTimeField()
    road_type = serializers.ChoiceField(choices=Booking.RoadType.choices)


class VehicleRequest(VehiclePreviewRequest, ConsentSerializer):
    pass


class BookingSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    resource_name = serializers.SerializerMethodField()
    owner_name = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source="customer.username", read_only=True)
    payment = PaymentSerializer(read_only=True, allow_null=True)
    billing_units = serializers.SerializerMethodField()
    negotiated = serializers.SerializerMethodField()
    estimated_cancellation = serializers.SerializerMethodField()
    esewa_attempt = serializers.SerializerMethodField()
    review_eligible = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ("id", "customer_name", "room", "vehicle", "resource_name", "owner_name", "road_type", "start_at", "end_at", "created_at", "expires_at", "cancelled_at", "completed_at", "completed_by", "status", "unit_price", "total_price", "payment", "esewa_attempt", "terms_version", "terms_accepted_at", "guests", "billing_units", "negotiated", "estimated_cancellation", "review_eligible")
        read_only_fields = fields

    def get_status(self, obj):
        return Booking.Status.EXPIRED if obj.status == Booking.Status.RESERVED and obj.expires_at <= timezone.now() else obj.status

    def get_esewa_attempt(self, obj):
        attempt = getattr(obj, 'esewa_attempt', None)
        return {'transaction_uuid': str(attempt.transaction_uuid), 'status': attempt.status} if attempt else None

    def get_review_eligible(self, obj):
        payment = getattr(obj, 'payment', None)
        return bool(obj.status in (Booking.Status.CONFIRMED, Booking.Status.COMPLETED)
                    and obj.end_at <= timezone.now() and payment and not hasattr(payment, 'refund'))

    def get_resource_name(self, obj):
        return f"{obj.room.hotel.name}: {obj.room.name}" if obj.room_id else obj.vehicle.name

    def get_owner_name(self, obj):
        return obj.room.hotel.owner.username if obj.room_id else obj.vehicle.owner.username

    def get_billing_units(self, obj):
        from .services import billable_days
        return billable_days(obj.start_at, obj.end_at)

    def get_negotiated(self, obj):
        from negotiations.models import Offer
        return bool(obj.vehicle_id and Offer.objects.filter(conversation__booking=obj, status=Offer.Status.ACCEPTED).exists())

    def get_estimated_cancellation(self, obj):
        if obj.status not in (Booking.Status.RESERVED, Booking.Status.CONFIRMED):
            return None
        amount = obj.payment.amount if hasattr(obj, 'payment') else obj.total_price
        fee, refund = refund_amounts(amount)
        return {"fee_percent": 5, "fee": str(fee), "refund": str(refund), "basis": str(amount)}
