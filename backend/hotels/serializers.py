from decimal import Decimal

from django.contrib.auth import get_user_model
from rest_framework import serializers

from accounts.models import User
from config.images import SafeImageField
from .models import Hotel, Room


class HotelSerializer(serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.filter(role=User.Role.HOTEL_OWNER, is_active=True, is_superuser=False))
    image = SafeImageField(required=False, allow_null=False, write_only=True)
    image_url = serializers.SerializerMethodField()
    owner_name = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Hotel
        fields = ("id", "name", "location", "description", "owner", "owner_name", "image", "image_url")

    def get_image_url(self, obj):
        return obj.image.url if obj.image else None


class RoomSerializer(serializers.ModelSerializer):
    image = SafeImageField(required=False, allow_null=False, write_only=True)
    image_url = serializers.SerializerMethodField()
    price_per_night = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    capacity = serializers.IntegerField(min_value=1, max_value=32767)

    class Meta:
        model = Room
        fields = ("id", "name", "description", "capacity", "price_per_night", "is_available", "image", "image_url")

    def get_image_url(self, obj):
        return obj.image.url if obj.image else None

    def validate_name(self, value):
        hotel = self.context["hotel"]
        matching = Room.objects.filter(hotel=hotel, name=value)
        if self.instance:
            matching = matching.exclude(pk=self.instance.pk)
        if matching.exists():
            raise serializers.ValidationError("A room with this name already exists in this hotel.")
        return value
