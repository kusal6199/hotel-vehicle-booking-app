from django.db.models.deletion import ProtectedError
from rest_framework import generics, permissions

from accounts.models import User
from accounts.assignment import save_with_owner
from bookings.services import ProtectedListing
from .models import Vehicle
from .serializers import VehicleSerializer


class VehicleManager(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return user.is_authenticated and (user.is_superuser or user.role == User.Role.VEHICLE_OWNER)


class VehicleQueryMixin:
    permission_classes = [VehicleManager]
    serializer_class = VehicleSerializer

    def get_queryset(self):
        user = self.request.user
        vehicles = Vehicle.objects.all() if user.is_superuser else Vehicle.objects.filter(owner=user)
        return vehicles.order_by("id")


class VehicleList(VehicleQueryMixin, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        owner = serializer.validated_data.get("owner") if self.request.user.is_superuser else self.request.user
        save_with_owner(serializer, owner, User.Role.VEHICLE_OWNER)


class VehicleDetail(VehicleQueryMixin, generics.RetrieveUpdateDestroyAPIView):
    def perform_update(self, serializer):
        owner = serializer.validated_data.get("owner")
        if owner is not None:
            save_with_owner(serializer, owner, User.Role.VEHICLE_OWNER)
        else:
            serializer.save()

    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as exc:
            raise ProtectedListing() from exc
