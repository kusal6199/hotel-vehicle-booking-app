from django.conf import settings
from rest_framework import generics, permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from .models import Booking
from .policy import POLICY_VERSION, TERMS
from .serializers import BookingSerializer, HotelRequest, HotelPreviewRequest, VehicleRequest, VehiclePreviewRequest
from .services import preview, reserve


class CustomerOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == User.Role.CUSTOMER and not request.user.is_superuser


class BookingPagination(PageNumberPagination):
    page_size = 25


class BookingList(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BookingSerializer
    pagination_class = BookingPagination

    def get_queryset(self):
        user = self.request.user
        queryset = Booking.objects.select_related("customer", "room__hotel", "vehicle", "payment__refund").order_by("-created_at", "-id")
        if user.is_superuser:
            return queryset
        if user.role == User.Role.CUSTOMER:
            return queryset.filter(customer=user)
        if user.role == User.Role.HOTEL_OWNER:
            return queryset.filter(room__hotel__owner=user)
        if user.role == User.Role.VEHICLE_OWNER:
            return queryset.filter(vehicle__owner=user)
        return queryset.none()


class BookingDetail(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = BookingSerializer

    def get_queryset(self):
        return BookingList.get_queryset(self)


class CurrentPolicy(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response({"version": POLICY_VERSION, "hold_minutes": settings.BOOKING_HOLD_MINUTES, "cancellation_fee_percent": 5, "terms": TERMS})


class HotelPreview(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = HotelPreviewRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        return Response(preview(customer=request.user, kind="room", resource_id=data["room_id"], start_at=data["start_at"], end_at=data["end_at"], guests=data["guests"]))


class VehiclePreview(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = VehiclePreviewRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        return Response(preview(customer=request.user, kind="vehicle", resource_id=data["vehicle_id"], start_at=data["start_at"], end_at=data["end_at"], road_type=data["road_type"]))


class HotelBooking(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = HotelRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        booking = reserve(customer=request.user, kind="room", resource_id=data["room_id"], start_at=data["start_at"], end_at=data["end_at"], guests=data["guests"], quote_token=data.get("quote_token"), terms_accepted=data["terms_accepted"], terms_version=data["terms_version"])
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class VehicleBooking(APIView):
    permission_classes = [CustomerOnly]

    def post(self, request):
        form = VehicleRequest(data=request.data)
        form.is_valid(raise_exception=True)
        data = form.validated_data
        booking = reserve(customer=request.user, kind="vehicle", resource_id=data["vehicle_id"], start_at=data["start_at"], end_at=data["end_at"], road_type=data["road_type"], quote_token=data.get("quote_token"), terms_accepted=data["terms_accepted"], terms_version=data["terms_version"])
        return Response(BookingSerializer(booking).data, status=status.HTTP_201_CREATED)


class CompleteBooking(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, booking_id):
        from payments.views import require_empty_body
        from .completion import complete_booking
        require_empty_body(request)
        if not request.user.is_superuser:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Super admin access required.')
        return Response(BookingSerializer(complete_booking(request.user, booking_id)).data)
