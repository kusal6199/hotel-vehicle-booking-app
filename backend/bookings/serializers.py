from datetime import datetime, time
from zoneinfo import ZoneInfo

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from payments.serializers import PaymentSerializer
from .models import Booking
from .policy import POLICY_VERSION


class ConsentSerializer(serializers.Serializer):
    terms_accepted = serializers.BooleanField()
    terms_version = serializers.CharField(max_length=32)

    def validate(self, attrs):
        if self.initial_data.get("terms_accepted") is not True:
            raise serializers.ValidationError({"terms_accepted": "You must accept the booking terms."})
        if attrs["terms_version"] != POLICY_VERSION:
            raise serializers.ValidationError({"terms_version": "Terms have changed. Reload and review the current terms."})
        return attrs


class HotelRequest(ConsentSerializer):
    room_id = serializers.IntegerField(min_value=1)
    check_in = serializers.DateField()
    check_out = serializers.DateField()

    def validate(self, attrs):
        attrs = super().validate(attrs)
        tz = ZoneInfo("Asia/Kathmandu")
        attrs["start_at"] = datetime.combine(attrs["check_in"], time(14), tzinfo=tz)
        attrs["end_at"] = datetime.combine(attrs["check_out"], time(14), tzinfo=tz)
        return attrs


class AwareDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value):
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else None
        except ValueError:
            parsed = None
        if parsed is None or timezone.is_naive(parsed):
            raise serializers.ValidationError("Provide an ISO 8601 date and time with a UTC offset.")
        return super().to_internal_value(value)


class VehicleRequest(ConsentSerializer):
    vehicle_id = serializers.IntegerField(min_value=1)
    start_at = AwareDateTimeField()
    end_at = AwareDateTimeField()
    road_type = serializers.ChoiceField(choices=Booking.RoadType.choices)


class BookingSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    resource_name = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source="customer.username", read_only=True)
    payment = PaymentSerializer(read_only=True, allow_null=True)

    class Meta:
        model = Booking
        fields = ("id", "customer_name", "room", "vehicle", "resource_name", "road_type", "start_at", "end_at", "created_at", "expires_at", "status", "unit_price", "total_price", "payment", "terms_version", "terms_accepted_at")
        read_only_fields = fields

    def get_status(self, obj):
        return Booking.Status.EXPIRED if obj.status == Booking.Status.RESERVED and obj.expires_at <= timezone.now() else obj.status

    def get_resource_name(self, obj):
        return f"{obj.room.hotel.name}: {obj.room.name}" if obj.room_id else obj.vehicle.name
