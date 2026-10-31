from decimal import Decimal

from django.db.models import Exists, Min, OuterRef, Prefetch, Q
from rest_framework import generics, permissions, serializers
from rest_framework.pagination import PageNumberPagination

from accounts.models import User
from hotels.models import Hotel, Room
from vehicles.models import Vehicle


class CatalogPagination(PageNumberPagination):
    page_size = 12


class HotelFilters(serializers.Serializer):
    location = serializers.CharField(required=False, max_length=200, allow_blank=True, trim_whitespace=True)
    guests = serializers.IntegerField(required=False, min_value=1, max_value=32767)
    max_price = serializers.DecimalField(required=False, max_digits=10, decimal_places=2, min_value=Decimal("0.01"))


class VehicleFilters(serializers.Serializer):
    location = serializers.CharField(required=False, max_length=200, allow_blank=True, trim_whitespace=True)
    seats = serializers.IntegerField(required=False, min_value=1, max_value=32767)
    max_price = serializers.DecimalField(required=False, max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    condition = serializers.ChoiceField(required=False, choices=Vehicle.Condition.choices)


class ImageMixin:
    def get_image_url(self, obj):
        return obj.image.url if obj.image else None


class PublicRoomSerializer(ImageMixin, serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()

    class Meta:
        model = Room
        fields = ("id", "name", "description", "capacity", "price_per_night", "image_url")


class PublicHotelSerializer(ImageMixin, serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    min_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True, allow_null=True)

    class Meta:
        model = Hotel
        fields = ("id", "name", "location", "description", "image_url", "min_price")


class PublicHotelDetailSerializer(PublicHotelSerializer):
    rooms = PublicRoomSerializer(source="available_rooms", many=True, read_only=True)

    class Meta(PublicHotelSerializer.Meta):
        fields = (*PublicHotelSerializer.Meta.fields, "rooms")


class PublicVehicleSerializer(ImageMixin, serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    owner_name = serializers.CharField(source="owner.username", read_only=True)

    class Meta:
        model = Vehicle
        fields = ("id", "name", "location", "description", "condition", "seating_capacity", "road_price_per_day", "off_road_price_per_day", "image_url", "owner_name")


class PublicView:
    authentication_classes = []
    permission_classes = [permissions.AllowAny]


def public_hotels():
    return Hotel.objects.filter(owner__is_active=True, owner__role=User.Role.HOTEL_OWNER).annotate(
        min_price=Min("rooms__price_per_night", filter=Q(rooms__is_available=True))
    ).order_by("id")


def public_vehicles():
    return Vehicle.objects.filter(is_available=True, owner__is_active=True, owner__role=User.Role.VEHICLE_OWNER).select_related("owner").order_by("id")


class HotelList(PublicView, generics.ListAPIView):
    serializer_class = PublicHotelSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        params = HotelFilters(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        values = params.validated_data
        hotels = public_hotels()
        if values.get("location"):
            hotels = hotels.filter(location__icontains=values["location"])
        if "guests" in values or "max_price" in values:
            rooms = Room.objects.filter(hotel_id=OuterRef("pk"), is_available=True)
            if "guests" in values:
                rooms = rooms.filter(capacity__gte=values["guests"])
            if "max_price" in values:
                rooms = rooms.filter(price_per_night__lte=values["max_price"])
            hotels = hotels.filter(Exists(rooms))
        return hotels


class HotelDetail(PublicView, generics.RetrieveAPIView):
    serializer_class = PublicHotelDetailSerializer
    queryset = public_hotels().prefetch_related(Prefetch("rooms", queryset=Room.objects.filter(is_available=True).order_by("id"), to_attr="available_rooms"))


class VehicleList(PublicView, generics.ListAPIView):
    serializer_class = PublicVehicleSerializer
    pagination_class = CatalogPagination

    def get_queryset(self):
        params = VehicleFilters(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        values = params.validated_data
        vehicles = public_vehicles()
        if values.get("location"):
            vehicles = vehicles.filter(location__icontains=values["location"])
        if "seats" in values:
            vehicles = vehicles.filter(seating_capacity__gte=values["seats"])
        if "max_price" in values:
            vehicles = vehicles.filter(road_price_per_day__lte=values["max_price"])
        if "condition" in values:
            vehicles = vehicles.filter(condition=values["condition"])
        return vehicles


class VehicleDetail(PublicView, generics.RetrieveAPIView):
    serializer_class = PublicVehicleSerializer
    queryset = public_vehicles()
