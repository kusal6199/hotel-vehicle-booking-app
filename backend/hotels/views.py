from collections.abc import Mapping

from django.shortcuts import get_object_or_404
from django.db.models.deletion import ProtectedError
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied, ValidationError

from accounts.models import User
from accounts.assignment import save_with_owner
from bookings.services import ProtectedListing
from .models import Hotel, Room
from .serializers import HotelSerializer, RoomSerializer


class HotelManager(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return user.is_authenticated and (user.is_superuser or user.role == User.Role.HOTEL_OWNER)


def accessible_hotels(user):
    return Hotel.objects.all() if user.is_superuser else Hotel.objects.filter(owner=user)


class HotelList(generics.ListCreateAPIView):
    permission_classes = [HotelManager]
    serializer_class = HotelSerializer

    def get_queryset(self):
        return accessible_hotels(self.request.user).order_by("id")

    def perform_create(self, serializer):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only a super admin can create hotels.")
        save_with_owner(serializer, serializer.validated_data["owner"], User.Role.HOTEL_OWNER)


class HotelDetail(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [HotelManager]
    serializer_class = HotelSerializer

    def get_queryset(self):
        return accessible_hotels(self.request.user)

    def update(self, request, *args, **kwargs):
        self.get_object()
        if not isinstance(request.data, Mapping):
            raise ValidationError("Expected an object.")
        if not request.user.is_superuser and set(request.data) - {"image"}:
            raise PermissionDenied("Only a super admin can change hotel details or ownership.")
        return super().update(request, *args, **kwargs)

    def perform_update(self, serializer):
        owner = serializer.validated_data.get("owner")
        if owner is not None:
            save_with_owner(serializer, owner, User.Role.HOTEL_OWNER)
        else:
            serializer.save()

    def perform_destroy(self, instance):
        if not self.request.user.is_superuser:
            raise PermissionDenied("Only a super admin can delete hotels.")
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ProtectedListing() from exc


class HotelRoomMixin:
    permission_classes = [HotelManager]
    serializer_class = RoomSerializer

    def hotel(self):
        if not hasattr(self, "_hotel"):
            self._hotel = get_object_or_404(accessible_hotels(self.request.user), pk=self.kwargs["hotel_id"])
        return self._hotel

    def get_queryset(self):
        return Room.objects.filter(hotel=self.hotel()).order_by("id")

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "hotel": self.hotel()}


class RoomList(HotelRoomMixin, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        serializer.save(hotel=self.hotel())


class RoomDetail(HotelRoomMixin, generics.RetrieveUpdateDestroyAPIView):
    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ProtectedListing() from exc
