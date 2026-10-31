from decimal import Decimal
from io import BytesIO
from uuid import uuid4
import warnings

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from accounts.models import User
from .models import Hotel, Room


class SafeImageField(serializers.FileField):
    """Decode and re-encode small JPEG/PNG images under a generated name."""
    def to_internal_value(self, data):
        upload = super().to_internal_value(data)
        if upload.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Image must be at most 5 MB.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(upload) as image:
                    if image.format not in ("JPEG", "PNG") or image.width * image.height > 16_000_000:
                        raise serializers.ValidationError("Use a JPEG or PNG up to 16 megapixels.")
                    image.load()
                    clean = image.convert("RGB") if image.format == "JPEG" else image.convert("RGBA")
                    out = BytesIO()
                    clean.save(out, format="PNG")
        except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise serializers.ValidationError("Invalid or unsafe image.")
        return ContentFile(out.getvalue(), name=f"{uuid4().hex}.png")


class HotelSerializer(serializers.ModelSerializer):
    owner = serializers.PrimaryKeyRelatedField(queryset=get_user_model().objects.filter(role=User.Role.HOTEL_OWNER, is_active=True, is_superuser=False))
    image = SafeImageField(required=False, allow_null=False, write_only=True)
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Hotel
        fields = ("id", "name", "location", "description", "owner", "image", "image_url")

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
