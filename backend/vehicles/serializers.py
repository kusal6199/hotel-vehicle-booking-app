from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.models import User
from config.images import SafeImageField
from .models import Vehicle


class VehicleSerializer(serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(
        queryset=get_user_model().objects.filter(role=User.Role.VEHICLE_OWNER, is_active=True, is_superuser=False),
        required=False,
    )
    image = SafeImageField(required=False, write_only=True)
    image_url = serializers.SerializerMethodField()
    owner_name = serializers.CharField(source="owner.username", read_only=True)
    seating_capacity = serializers.IntegerField(min_value=1, max_value=32767)
    road_price_per_day = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    off_road_price_per_day = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = Vehicle
        fields = ("id", "owner", "owner_name", "name", "location", "description", "condition", "seating_capacity", "road_price_per_day", "off_road_price_per_day", "is_available", "image", "image_url")

    def get_image_url(self, obj):
        return obj.image.url if obj.image else None

    def validate(self, attrs):
        user = self.context["request"].user
        if not user.is_superuser and "owner" in self.initial_data:
            raise serializers.ValidationError({"owner": "Only a super admin can assign an owner."})
        if user.is_superuser and self.instance is None and "owner" not in attrs:
            raise serializers.ValidationError({"owner": "Select a vehicle owner."})
        road = attrs.get("road_price_per_day", self.instance.road_price_per_day if self.instance else None)
        off_road = attrs.get("off_road_price_per_day", self.instance.off_road_price_per_day if self.instance else None)
        if road is not None and off_road is not None and off_road <= road:
            raise serializers.ValidationError({"off_road_price_per_day": "Off-road price must be higher than the road price."})
        return attrs
